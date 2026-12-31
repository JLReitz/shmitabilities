"""Ontology files and explicit Concept connection analysis.

Profile checks cover each authored role. The connection extractor rejects EL
expressions it cannot map to explicit Concept links.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, MutableMapping, Optional, Set, Tuple
from urllib.parse import unquote

from . import ontology_helper, ontology_modules
from .connections import document_tags
from .document import Document, DocumentCache, load_document
from .errors import KnowledgeError, OperationalError
from .investment import property_counts
from .measurements import count, measure
from .paths import markdown_targets, resolve_internal


@dataclass(frozen=True)
class TermMatch:
    concept: Path
    tag: str
    term: str
    kind: str
    match: str


@dataclass(frozen=True)
class OntologyFact:
    """One subject-predicate-object triple with structural Markdown provenance.

    ``links`` pairs each originating source document with its target using
    root-relative paths. Only renderers join the pairs into a display string;
    internal code never parses a joined string back into paths.
    """

    subject: str
    predicate: str
    object: str
    derived: bool
    links: Tuple[Tuple[str, str], ...] = ()

    @property
    def link(self) -> str:
        """Return the rendered provenance display string for this fact."""
        return ", ".join(
            f"/{source} -> /{target}" for source, target in self.links
        )


@dataclass(frozen=True)
class Requirement:
    concept: Path
    source_class: str
    property: str
    target_class: str
    direction: str
    question: str
    links: Tuple[Path, ...]


@dataclass
class OntologySnapshot:
    terms: Tuple[TermMatch, ...]
    facts: Tuple[OntologyFact, ...]
    requirements: Tuple[Requirement, ...]
    qualifying_links: Dict[Path, Set[Tuple[Path, Path]]]

    def connection_counts(self, concept: Path) -> Tuple[int, int, int]:
        requirements = [item for item in self.requirements if item.concept == concept.resolve()]
        return (
            *property_counts(requirements),
            len(self.qualifying_links.get(concept.resolve(), set())),
        )


ScopeKey = Tuple[Tuple[Path, ...], Optional[Path]]
ScopeCache = MutableMapping[ScopeKey, OntologySnapshot]


@dataclass(frozen=True)
class TermIndex:
    """Cache taggable terms and their labels for one module set."""

    kinds: Dict[str, Set[str]]
    labels: Dict[str, Set[str]]


@dataclass(frozen=True)
class ClosureResult:
    """Keep one OWL RL result separate from the inputs that produced it."""

    graph: object
    module: frozenset
    intrinsic_assertions: frozenset
    authored_assertions: frozenset
    derived: frozenset


class EffectiveOntologyContext:
    """Own one module set's views, profiles, reasoners, and RL closures.

    A context is created by :class:`OntologyContextCache` and remains valid
    until that cache closes it. Graph attributes are read-only by contract.
    The context owns its requirement session and, when assertion
    qualification is requested and the requirement-free view differs from
    the requirement view, one additionally prepared qualification session.
    """

    def __init__(
        self,
        root: Path,
        module_paths: Tuple[Path, ...],
        shared,
        el_graph,
        rl_graph,
        terms: TermIndex,
        session,
    ):
        self.root = root
        self.module_paths = module_paths
        self.endpoints = tuple(module.parent / "index.md" for module in module_paths)
        self.shared = shared
        self.el_graph = el_graph
        self.rl_graph = rl_graph
        self.terms = terms
        self.session = session
        self.qualification = None
        self._qualification_error: Optional[KnowledgeError] = None
        self.scope = " + ".join(path.relative_to(root).as_posix() for path in module_paths)
        self._intrinsic: Dict[tuple, ClosureResult] = {}
        self._expanded: Dict[tuple, ClosureResult] = {}

    def qualification_session(self):
        """Return the session that classifies endpoints for authored assertions.

        Assertion qualification excludes Requirement assumptions: it reasons
        over the requirement-free view (Shared plus Inference declarations).
        The session is prepared at most once per context. When that view is
        equivalent to the requirement view, the existing session is reused;
        otherwise one additional session is prepared from the requirement-free
        view and owned by this context until the cache closes it.

        Raises:
            KnowledgeError: The reasoning input is invalid or its runtime
                is unavailable. Cached failures preserve their error type.
        """
        if self.qualification is not None:
            return self.qualification
        if self._qualification_error is not None:
            raise self._qualification_error
        if frozenset(self.el_graph) == frozenset(self.rl_graph):
            self.qualification = self.session
            return self.qualification
        try:
            prepared = ontology_helper.EntailmentSession(
                self.root, self.endpoints, el_graph=self.rl_graph
            )
        except KnowledgeError as exc:
            self._qualification_error = exc
            raise
        self.qualification = prepared
        return prepared

    def intrinsic_closure(self, assertions) -> ClosureResult:
        """Expand this context's RL module graph and intrinsic assertions once."""
        batch = frozenset(assertions)
        key = _assertion_key(batch)
        stored = self._intrinsic.get(key)
        if stored is not None:
            count("intrinsic_closure_cache_hit", self.scope)
            return stored
        count("intrinsic_closure_cache_miss", self.scope)
        rdf, owlrl = _rdf_modules()
        graph = rdf.Graph()
        graph += self.rl_graph
        for triple in batch:
            graph.add(triple)
        with measure("owl_rl_expansion", f"{self.scope} intrinsic"):
            owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(graph)
        module = frozenset(self.rl_graph)
        result = ClosureResult(
            graph,
            module,
            batch,
            frozenset(),
            frozenset(set(graph) - module - batch),
        )
        self._intrinsic[key] = result
        return result

    def closure(self, assertions, authored_assertions) -> ClosureResult:
        """Add authored assertions to an intrinsic closure and expand once.

        An empty authored batch returns the intrinsic closure directly.
        """
        intrinsic = self.intrinsic_closure(assertions)
        authored = frozenset(authored_assertions)
        if not authored:
            count("authored_closure_skipped", self.scope)
            return intrinsic
        key = (_assertion_key(intrinsic.intrinsic_assertions), _assertion_key(authored))
        stored = self._expanded.get(key)
        if stored is not None:
            count("authored_closure_cache_hit", self.scope)
            return stored
        count("authored_closure_cache_miss", self.scope)
        rdf, owlrl = _rdf_modules()
        graph = rdf.Graph()
        graph += intrinsic.graph
        for triple in authored:
            graph.add(triple)
        with measure("owl_rl_expansion", f"{self.scope} authored"):
            owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(graph)
        result = ClosureResult(
            graph,
            intrinsic.module,
            intrinsic.intrinsic_assertions,
            authored,
            frozenset(set(graph) - intrinsic.module - intrinsic.intrinsic_assertions - authored),
        )
        self._expanded[key] = result
        return result


class OntologyContextCache:
    """Prepare and own effective ontology contexts for one command.

    Views, term indices, and live contexts are keyed by a sorted module path
    tuple. A command prepares each reasoning session once per distinct
    reasoning input: every context owns its requirement session, plus a
    qualification session only when assertion qualification is requested and
    the requirement-free view differs from the requirement view. Preparation
    errors are cached and re-raised for dependent scopes. :meth:`close`
    disposes every prepared session exactly once; command boundaries call it
    on success, error, and interruption paths.
    """

    def __init__(self, root: Path):
        self.root = root.resolve()
        self._views: Dict[Tuple[Path, ...], tuple] = {}
        self._view_errors: Dict[Tuple[Path, ...], KnowledgeError] = {}
        self._terms: Dict[Tuple[Path, ...], TermIndex] = {}
        self._term_errors: Dict[Tuple[Path, ...], KnowledgeError] = {}
        self._contexts: Dict[Tuple[Path, ...], EffectiveOntologyContext] = {}
        self._context_errors: Dict[Tuple[Path, ...], KnowledgeError] = {}
        self._closed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    @property
    def closed(self) -> bool:
        """Return whether the cache has disposed its reasoner sessions."""
        return self._closed

    def local_paths(self, endpoint: Path) -> Tuple[Path, ...]:
        """Return the sorted module chain that applies to one endpoint."""
        return tuple(sorted(ontology_modules.module_paths(self.root, Path(endpoint))))

    def union_paths(self, endpoints) -> Tuple[Path, ...]:
        """Return the sorted module union that applies to all endpoints."""
        return tuple(
            sorted(
                {path for endpoint in endpoints for path in ontology_modules.module_paths(self.root, Path(endpoint))}
            )
        )

    def views(self, module_paths):
        """Return cached shared, EL, and RL views for one module set."""
        key = tuple(module_paths)
        error = self._view_errors.get(key)
        if error is not None:
            raise error
        stored = self._views.get(key)
        if stored is not None:
            count("ontology_view_cache_hit", _module_scope(self.root, key))
            return stored
        count("ontology_view_cache_miss", _module_scope(self.root, key))
        try:
            stored = ontology_modules.load_module_views(self.root, key)
        except KnowledgeError as exc:
            self._view_errors[key] = str(exc)
            raise
        self._views[key] = stored
        return stored

    def term_index(self, module_paths) -> TermIndex:
        """Return cached taggable terms and labels for one module set."""
        key = tuple(module_paths)
        error = self._term_errors.get(key)
        if error is not None:
            raise error
        stored = self._terms.get(key)
        if stored is not None:
            count("ontology_term_index_cache_hit", _module_scope(self.root, key))
            return stored
        count("ontology_term_index_cache_miss", _module_scope(self.root, key))
        try:
            rdf, _ = _rdf_modules()
            shared, _, _ = self.views(key)
            kinds = _term_kinds(shared, rdf)
            labels: Dict[str, Set[str]] = {}
            for term, label in shared.subject_objects(rdf.RDFS.label):
                labels.setdefault(str(term), set()).add(str(label))
            stored = TermIndex(kinds, labels)
        except KnowledgeError as exc:
            self._term_errors[key] = str(exc)
            raise
        self._terms[key] = stored
        return stored

    def local_term_index(self, endpoint: Path) -> TermIndex:
        """Return the term index for one endpoint's local module chain."""
        return self.term_index(self.local_paths(endpoint))

    def context(self, module_paths) -> EffectiveOntologyContext:
        """Return the prepared context for one sorted module set.

        The returned context remains owned by this cache. A preparation
        failure is cached for the same module set and re-raised unchanged.
        """
        key = tuple(module_paths)
        error = self._context_errors.get(key)
        if error is not None:
            raise error
        stored = self._contexts.get(key)
        if stored is not None:
            count("ontology_context_cache_hit", _module_scope(self.root, key))
            return stored
        count("ontology_context_cache_miss", _module_scope(self.root, key))
        session = None
        try:
            terms = self.term_index(key)
            shared, el_graph, rl_graph = self.views(key)
            endpoints = tuple(module.parent / "index.md" for module in key)
            ontology_helper.validate(self.root, endpoints, views=(el_graph, rl_graph))
            session = ontology_helper.EntailmentSession(self.root, endpoints, el_graph=el_graph)
            stored = EffectiveOntologyContext(
                self.root,
                key,
                shared,
                el_graph,
                rl_graph,
                terms,
                session,
            )
        except BaseException as exc:
            if session is not None:
                session.close()
            if isinstance(exc, KnowledgeError):
                self._context_errors[key] = exc
            raise
        self._contexts[key] = stored
        return stored

    def local_context(self, endpoint: Path) -> EffectiveOntologyContext:
        """Return the prepared context for one endpoint's local chain."""
        return self.context(self.local_paths(endpoint))

    def union_context(self, endpoints) -> EffectiveOntologyContext:
        """Return the prepared context for all endpoints' module union."""
        return self.context(self.union_paths(endpoints))

    def close(self) -> None:
        """Dispose every prepared reasoner session exactly once.

        Repeated calls have no effect. Interrupted commands may call this from
        a context manager without losing a prepared session.
        """
        if self._closed:
            return
        self._closed = True
        for context in self._contexts.values():
            context.session.close()
            if context.qualification is not None and context.qualification is not context.session:
                context.qualification.close()


def _module_scope(root: Path, paths) -> str:
    return " + ".join(Path(path).resolve().relative_to(root).as_posix() for path in paths)


def _assertion_key(triples) -> tuple:
    return tuple(sorted((str(subject), str(predicate), str(object_)) for subject, predicate, object_ in triples))


def _rdf_modules():
    try:
        import owlrl
        import rdflib
    except ImportError as exc:
        raise OperationalError(
            "ontology support requires the rdflib and owlrl Python packages"
        ) from exc
    return rdflib, owlrl


def load_ontology(root: Path):
    """Read the effective role views for the root module."""
    shared, el, rl = ontology_modules.load_views(root, (root / "index.md",))
    return shared, el - shared, rl - shared


def _local_name(uri: str) -> str:
    return unquote(uri.rsplit("#", 1)[-1].rsplit("/", 1)[-1])


def _closure(edges: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    result = {node: set(parents) | {node} for node, parents in edges.items()}
    for parents in list(edges.values()):
        for parent in parents:
            result.setdefault(parent, {parent})
    changed = True
    while changed:
        changed = False
        for node, parents in result.items():
            implied = set(parents)
            for parent in list(parents):
                implied.update(result.get(parent, {parent}))
            if implied != parents:
                result[node] = implied
                changed = True
    return result


def _hierarchy(graph, predicate: str) -> Dict[str, Set[str]]:
    edges: Dict[str, Set[str]] = {}
    for subject, obj in graph.subject_objects(predicate):
        edges.setdefault(str(subject), set()).add(str(obj))
    return _closure(edges)


def _term_kinds(graph, rdf) -> Dict[str, Set[str]]:
    kinds: Dict[str, Set[str]] = {}
    for subject in graph.subjects(rdf.RDF.type, rdf.OWL.Class):
        kinds.setdefault(str(subject), set()).add("class")
    for subject in graph.subjects(rdf.RDF.type, rdf.RDFS.Class):
        kinds.setdefault(str(subject), set()).add("class")
    for role in (rdf.OWL.ObjectProperty, rdf.OWL.DatatypeProperty, rdf.RDF.Property):
        for subject in graph.subjects(rdf.RDF.type, role):
            kinds.setdefault(str(subject), set()).add("property")
    for subject in graph.subjects(rdf.RDF.type, rdf.OWL.NamedIndividual):
        kinds.setdefault(str(subject), set()).add("individual")
    for iri, roles in kinds.items():
        if len(roles) > 1:
            raise KnowledgeError(f"ontology term {iri} has multiple taggable kinds: " + ", ".join(sorted(roles)))
    return kinds


def _match(tag: str, kinds: Dict[str, Set[str]], labels: Dict[str, Set[str]], path: Path) -> Tuple[Optional[str], str]:
    matches = [iri for iri in kinds if tag in labels.get(iri, set())]
    tier = "rdfs:label"
    if not matches:
        matches = [iri for iri in kinds if tag == _local_name(iri)]
        tier = "IRI local name"
    if len(matches) > 1:
        raise KnowledgeError(f"{path}: tag {tag!r} ambiguously matches {tier}: " + ", ".join(sorted(matches)))
    return (matches[0] if matches else None), tier


def tag_classification(
    root: Path,
    document: Document,
    contexts: Optional[OntologyContextCache] = None,
):
    """Classify tags in this document's effective ontology.

    Return ``(matched_terms, declared_plain, unmatched)`` as tuples of tag
    strings. Ontology terms take precedence over case-sensitive plainTag
    annotations on the effective ontology's vocabulary ontology.

    Args:
        root: Knowledge tree root.
        document: Document whose local module chain supplies term definitions.
        contexts: Optional command-scoped ontology context cache.
    """
    rdf, _ = _rdf_modules()
    owned = contexts is None
    cache = contexts or OntologyContextCache(root)
    try:
        terms = cache.local_term_index(document.path)
        shared = cache.views(cache.local_paths(document.path))[0]
        plain_property = rdf.URIRef("urn:shmitty:knowledge:plainTag")
        plain = {str(value) for value in shared.objects(None, plain_property) if isinstance(value, rdf.Literal)}
        matched, declared_plain, unmatched = [], [], []
        for tag in document_tags(document):
            iri, _ = _match(tag, terms.kinds, terms.labels, document.path)
            if iri:
                matched.append(tag)
            elif tag in plain:
                declared_plain.append(tag)
            else:
                unmatched.append(tag)
        return tuple(matched), tuple(declared_plain), tuple(unmatched)
    finally:
        if owned:
            cache.close()


def term_tag_matches(
    root: Path,
    document: Document,
    contexts: Optional[OntologyContextCache] = None,
) -> Tuple[TermMatch, ...]:
    """Return the ontology term matched by each tag in one document.

    Args:
        root: Knowledge tree root.
        document: Document whose local module chain supplies term definitions.
        contexts: Optional command-scoped ontology context cache.

    Returns:
        One match for each tag that names a class, property, or individual.

    Raises:
        KnowledgeError: The effective ontology or a tag match is invalid.
    """
    owned = contexts is None
    cache = contexts or OntologyContextCache(root)
    try:
        terms = cache.local_term_index(document.path)
        matches = []
        for tag in document_tags(document):
            iri, tier = _match(tag, terms.kinds, terms.labels, document.path)
            if iri:
                matches.append(
                    TermMatch(
                        document.path.resolve(),
                        tag,
                        iri,
                        ", ".join(sorted(terms.kinds[iri])),
                        tier,
                    )
                )
        return tuple(matches)
    finally:
        if owned:
            cache.close()


def _explicit_links(
    root: Path,
    concept: Document,
    document_cache: Optional[DocumentCache] = None,
    restrict: Optional[Set[Path]] = None,
) -> Set[Path]:
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    links = set()
    # The topic index contents serializes structural children, not authored links.
    text = concept.body
    for raw in markdown_targets(concept.body, text):
        target = resolve_internal(root, concept.path, raw)
        if target is None or not target.is_file() or target.suffix != ".md":
            continue
        resolved = target.resolve()
        if restrict is not None and resolved not in restrict:
            continue
        if document_cache.document(resolved).metadata.get("type") == "Concept":
            links.add(resolved)
    return links


def _term_classes(term: str, kinds: Dict[str, Set[str]], graph, rdf, hierarchy: Dict[str, Set[str]]) -> Set[str]:
    classes: Set[str] = set()
    if "class" in kinds[term]:
        classes.update(hierarchy.get(term, {term}))
    if "individual" in kinds[term]:
        for klass in graph.objects(rdf.URIRef(term), rdf.RDF.type):
            if isinstance(klass, rdf.URIRef):
                classes.update(hierarchy.get(str(klass), {str(klass)}))
    return classes


def _render_expression(expression) -> str:
    if isinstance(expression, str):
        return expression
    if expression[0] == "and":
        return " and ".join(_render_expression(member) for member in expression[1])
    if expression[0] == "some":
        return "some(" + expression[1] + ", " + _render_expression(expression[2]) + ")"
    if expression[0] == "one":
        return "one(" + expression[1] + ")"
    return str(expression)


def _expression_parser(graph, rdf):
    def members(head):
        output = []
        seen = set()
        while head != rdf.RDF.nil:
            if head in seen:
                raise KnowledgeError("cyclic OWL intersection list")
            seen.add(head)
            first = list(graph.objects(head, rdf.RDF.first))
            rest = list(graph.objects(head, rdf.RDF.rest))
            if len(first) != 1 or len(rest) != 1:
                raise KnowledgeError("malformed OWL intersection list")
            output.append(first[0])
            head = rest[0]
        return output

    def parse_expression(node):
        if isinstance(node, rdf.URIRef):
            return str(node)
        if not isinstance(node, rdf.BNode):
            raise KnowledgeError(f"unsupported EL class expression: {node}")
        intersections = list(graph.objects(node, rdf.OWL.intersectionOf))
        if intersections:
            if len(intersections) != 1:
                raise KnowledgeError(f"ambiguous OWL intersection: {node}")
            return (
                "and",
                tuple(
                    sorted(
                        (parse_expression(member) for member in members(intersections[0])),
                        key=_render_expression,
                    )
                ),
            )
        enumerations = list(graph.objects(node, rdf.OWL.oneOf))
        if enumerations:
            if len(enumerations) != 1:
                raise KnowledgeError(f"ambiguous OWL enumeration: {node}")
            values = members(enumerations[0])
            if len(values) != 1 or not isinstance(values[0], rdf.URIRef):
                raise KnowledgeError(f"unsupported OWL enumeration: {node}")
            return ("one", str(values[0]))
        properties = list(graph.objects(node, rdf.OWL.onProperty))
        fillers = list(graph.objects(node, rdf.OWL.someValuesFrom))
        values = list(graph.objects(node, rdf.OWL.hasValue))
        if (
            (node, rdf.RDF.type, rdf.OWL.Restriction) in graph
            and len(properties) == 1
            and len(values) == 1
            and isinstance(properties[0], rdf.URIRef)
            and isinstance(values[0], rdf.URIRef)
        ):
            if (properties[0], rdf.RDF.type, rdf.OWL.DatatypeProperty) in graph:
                raise KnowledgeError(f"unsupported EL data value restriction: {node}")
            return ("some", str(properties[0]), ("one", str(values[0])))
        if (
            (node, rdf.RDF.type, rdf.OWL.Restriction) in graph
            and len(properties) == 1
            and len(fillers) == 1
            and isinstance(properties[0], rdf.URIRef)
        ):
            if (properties[0], rdf.RDF.type, rdf.OWL.DatatypeProperty) in graph:
                raise KnowledgeError(f"unsupported EL data restriction: {node}")
            return ("some", str(properties[0]), parse_expression(fillers[0]))
        raise KnowledgeError(f"unsupported EL class expression: {node}")

    return parse_expression, members


def _requirement_candidates(graph, rdf) -> List[Tuple[object, str, object, str, str]]:
    parse_expression, _ = _expression_parser(graph, rdf)

    def conjunction(values):
        ordered = tuple(sorted(map(parse_expression, values), key=_render_expression))
        return ordered[0] if len(ordered) == 1 else ("and", ordered)

    # Read the authored EL view before closure. A signature asks a question
    # without adding an existential axiom to either reasoning session.
    candidates = []
    properties = set(graph.subjects(rdf.RDF.type, rdf.OWL.ObjectProperty))
    for name in ("outbound", "inbound"):
        annotation = rdf.URIRef("urn:shmitty:knowledge:" + name)
        for subject in graph.subjects(annotation):
            if subject not in properties:
                raise KnowledgeError(f"{subject}: {name} question needs an object property")
    for prop in sorted(properties):
        domains = list(graph.objects(prop, rdf.RDFS.domain))
        ranges = list(graph.objects(prop, rdf.RDFS.range))
        questions = []
        for direction in ("outbound", "inbound"):
            annotation = rdf.URIRef("urn:shmitty:knowledge:" + direction)
            values = list(graph.objects(prop, annotation))
            if len(values) > 1:
                raise KnowledgeError(f"{prop}: expected one {direction} question")
            for value in values:
                if not isinstance(value, rdf.Literal) or not isinstance(value.toPython(), str) or not str(value).strip():
                    raise KnowledgeError(f"{prop}: expected nonempty {direction} question text")
                questions.append((direction, str(value)))
        if domains and ranges:
            if not questions:
                raise KnowledgeError(f"{prop}: complete property needs an outbound or inbound question")
            for direction, question in questions:
                candidates.append((conjunction(domains), str(prop), conjunction(ranges), direction, question))
        elif questions:
            raise KnowledgeError(f"{prop}: directional question requires both domain and range")
    return candidates


def _build_snapshot_scoped(
    root: Path,
    endpoints,
    structural_source=None,
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
    individual_topics: Optional[Mapping[Path, Tuple[Path, ...]]] = None,
) -> OntologySnapshot:
    """Analyze only the effective ontology of directly participating Concepts.

    Endpoint tags use each endpoint's local module chain. Cross-endpoint
    reasoning uses the sorted union of those chains. Module views and profiles,
    one query-only EL reasoner, and intrinsic and authored RL closures are
    prepared once per input set and owned by ``contexts``.

    ``individual_topics`` maps each individual topic's authoritative index to
    the Concept documents describing that individual. Class tags on a
    supporting document do not directly assign types to the individual; only
    the authoritative index classifies it. Individual obligations count once
    on the index. Obligations introduced by a supporting document's own
    classes stay local. Fulfilling links retain their actual source.
    """
    rdf, _ = _rdf_modules()
    root = root.resolve()
    # Sort concept paths so persisted scope records keep one concept order
    # regardless of the order in which callers name endpoints.
    selected_paths = tuple(sorted({Path(path).resolve() for path in endpoints}))
    from .catalog import is_support_document

    cache = document_cache or DocumentCache(loader=load_document)
    concepts = {}
    for path in selected_paths:
        if is_support_document(path.relative_to(root).as_posix()):
            continue
        try:
            document = cache.document(path)
        except KnowledgeError:
            continue
        if document.metadata.get("type") == "Concept":
            concepts[path] = document
    authority_of: Dict[Path, Path] = {}
    supporting: Set[Path] = set()
    for authority, members in (individual_topics or {}).items():
        authority = authority.resolve()
        for member in members:
            member = member.resolve()
            authority_of[member] = authority
            if member != authority:
                supporting.add(member)
    owned = contexts is None
    active = contexts or OntologyContextCache(root)
    try:
        context = active.union_context(tuple(concepts) or (root / "index.md",))
        kinds = context.terms.kinds
        el_graph = context.el_graph
        _validate_property_signatures(kinds, context.rl_graph, rdf)
        matches: List[TermMatch] = []
        tags_by_path: Dict[Path, Set[str]] = {}
        for path, concept in concepts.items():
            local_terms = active.local_term_index(path)
            terms = set()
            for tag in document_tags(concept):
                iri, tier = _match(
                    tag,
                    local_terms.kinds,
                    local_terms.labels,
                    path,
                )
                if iri:
                    terms.add(iri)
                    matches.append(
                        TermMatch(
                            path,
                            tag,
                            iri,
                            ", ".join(sorted(local_terms.kinds[iri])),
                            tier,
                        )
                    )
            tags_by_path[path] = terms
        class_edges = _hierarchy(el_graph, rdf.RDFS.subClassOf)
        for left, right in el_graph.subject_objects(rdf.OWL.equivalentClass):
            class_edges.setdefault(str(left), {str(left)}).add(str(right))
            class_edges.setdefault(str(right), {str(right)}).add(str(left))
        class_edges = _closure(class_edges)
        requirements = _requirement_candidates(el_graph, rdf)
        assertions = rdf.Graph()
        # Import only classification evidence. Adding the index as an endpoint
        # would also import unrelated links and requirements into this scope.
        classification = dict(tags_by_path)
        for path in supporting.intersection(tags_by_path):
            authority = authority_of[path]
            if authority not in classification:
                classification[authority] = {
                    match.term for match in term_tag_matches(root, cache.document(authority), active)
                }
        for path, terms in classification.items():
            if path in supporting:
                continue
            individuals = [term for term in terms if "individual" in kinds[term]]
            classes = [term for term in terms if "class" in kinds[term]]
            for individual in individuals:
                for klass in classes:
                    assertions.add(
                        (
                            rdf.URIRef(individual),
                            rdf.RDF.type,
                            rdf.URIRef(klass),
                        )
                    )
        explicit = {
            path: _explicit_links(
                root,
                doc,
                cache,
                restrict=set(concepts),
            )
            for path, doc in concepts.items()
        }
        intrinsic_assertions = frozenset(assertions)
        intrinsic = context.intrinsic_closure(intrinsic_assertions)
        # Same-direction fulfillment can use RL-derived subproperties and class
        # memberships, including axioms authored only in the Inference role.
        rl_prop_edges = _hierarchy(intrinsic.graph, rdf.RDFS.subPropertyOf)
        rl_class_edges = _hierarchy(intrinsic.graph, rdf.RDFS.subClassOf)
        for node, parents in class_edges.items():
            rl_class_edges.setdefault(node, {node}).update(parents)
        rl_class_edges = _closure(rl_class_edges)
        session = context.session
        # Assertion qualification classifies endpoints from requirement-free
        # evidence: Shared and Inference declarations plus authored tag
        # evidence, never Requirement assumptions.
        qual_edges = _hierarchy(intrinsic.graph, rdf.RDFS.subClassOf)
        qualification = None
        parse_signature, _ = _expression_parser(context.rl_graph, rdf)
        authored_links: Dict[Tuple[str, str, str], Set[str]] = {}
        link_properties: Dict[Tuple[Path, Path], Set[str]] = {}
        authored = rdf.Graph()
        for source, targets in explicit.items():
            # Structural-only pairs fulfill directly in the requirement loop
            # and never author property facts, so assertion qualification
            # processes only the source's authored body links.
            for target in targets:
                source_terms = tags_by_path[source]
                target_terms = tags_by_path[target]
                for prop, kind in kinds.items():
                    if "property" not in kind:
                        continue
                    # A directly asserted property qualifies only through its
                    # own explicit domain and range. Inherited declarations
                    # and requirements never supply assertion evidence; a
                    # property missing either declaration stays available for
                    # inference without producing authored facts.
                    domains = {
                        parse_signature(value)
                        for value in context.rl_graph.objects(rdf.URIRef(prop), rdf.RDFS.domain)
                    }
                    ranges = {
                        parse_signature(value)
                        for value in context.rl_graph.objects(rdf.URIRef(prop), rdf.RDFS.range)
                    }
                    if not (domains and ranges):
                        continue
                    if qualification is None:
                        qualification = context.qualification_session()

                    def qualifies(
                        source_classes,
                        source_individuals,
                        target_classes,
                        target_individuals,
                    ):
                        return all(
                            qualification.all_terms_subclass(
                                source_classes,
                                source_individuals,
                                domain,
                            )
                            for domain in domains
                        ) and all(
                            qualification.all_terms_subclass(
                                target_classes,
                                target_individuals,
                                range_class,
                            )
                            for range_class in ranges
                        )

                    source_classes = set().union(
                        *(_term_classes(v, kinds, intrinsic.graph, rdf, qual_edges) for v in source_terms)
                    )
                    target_classes = set().union(
                        *(_term_classes(v, kinds, intrinsic.graph, rdf, qual_edges) for v in target_terms)
                    )
                    source_individuals = {v for v in source_terms if "individual" in kinds[v]}
                    target_individuals = {v for v in target_terms if "individual" in kinds[v]}
                    if not qualifies(
                        source_classes,
                        source_individuals,
                        target_classes,
                        target_individuals,
                    ):
                        continue
                    link_properties.setdefault((source, target), set()).add(prop)
                    for a in source_terms:
                        a_classes = _term_classes(a, kinds, intrinsic.graph, rdf, qual_edges)
                        for b in target_terms:
                            b_classes = _term_classes(b, kinds, intrinsic.graph, rdf, qual_edges)
                            a_individuals = {a} if "individual" in kinds[a] else set()
                            b_individuals = {b} if "individual" in kinds[b] else set()
                            if not qualifies(
                                a_classes,
                                a_individuals,
                                b_classes,
                                b_individuals,
                            ):
                                continue
                            triple = (
                                rdf.URIRef(a),
                                rdf.URIRef(prop),
                                rdf.URIRef(b),
                            )
                            authored.add(triple)
                            authored_links.setdefault((a, prop, b), set()).add(
                                (
                                    source.resolve().relative_to(root).as_posix(),
                                    target.resolve().relative_to(root).as_posix(),
                                )
                            )
        closure = context.closure(intrinsic_assertions, authored)
        rl_graph = closure.graph
        tracked_terms = set().union(*tags_by_path.values()) if tags_by_path else set()
        property_terms = {term for term, roles in kinds.items() if "property" in roles}
        facts = tuple(
            sorted(
                (
                    OntologyFact(
                        str(s),
                        str(p),
                        str(o),
                        (s, p, o) in closure.derived,
                        tuple(sorted(authored_links.get((str(s), str(p), str(o)), set()))),
                    )
                    for s, p, o in rl_graph
                    if str(s) in tracked_terms
                    and isinstance(o, rdf.URIRef)
                    and (
                        (p == rdf.RDF.type and str(o) in kinds and "class" in kinds[str(o)])
                        or (str(o) in tracked_terms and (str(p) in property_terms or p == rdf.OWL.sameAs))
                        # A tagged named individual can relate to any ontology
                        # individual, including one that another document
                        # identifies. Keep the fact so the semantic graph can
                        # attribute both endpoints.
                        or ("individual" in kinds.get(str(s), ()) and str(p) in property_terms)
                    )
                ),
                key=lambda item: (item.subject, item.predicate, item.object),
            )
        )
        records = []
        qualifying: Dict[Path, Set[Tuple[Path, Path]]] = {}
        for path, terms in tags_by_path.items():
            individuals = {term for term in terms if "individual" in kinds[term]}
            individual_classes = set()
            for term in individuals:
                for klass in rl_graph.objects(rdf.URIRef(term), rdf.RDF.type):
                    if isinstance(klass, rdf.URIRef):
                        individual_classes.update(rl_class_edges.get(str(klass), {str(klass)}))
            applicable = individual_classes.copy()
            for term in terms:
                if "class" in kinds[term]:
                    applicable.update(rl_class_edges.get(term, {term}))

            for source_class, prop, target_class, direction, question in requirements:
                inbound = direction == "inbound"
                selector = target_class if inbound else source_class
                if not session.all_terms_subclass(applicable, individuals, selector):
                    continue
                owner = path
                if path in supporting and session.all_terms_subclass(individual_classes, individuals, selector):
                    owner = authority_of[path]
                links = []
                for peer in sorted(set(concepts) - {path}):
                    edge = (peer, path) if inbound else (path, peer)
                    properties = link_properties.get(edge, set())
                    structural = not inbound and structural_source == path and peer not in explicit[path]
                    if not structural and not any(prop in rl_prop_edges.get(p, {p}) for p in properties):
                        continue
                    terms = tags_by_path[peer]
                    classes = set().union(
                        *(_term_classes(term, kinds, rl_graph, rdf, rl_class_edges) for term in terms)
                    )
                    named = (term for term in terms if "individual" in kinds[term])
                    if session.all_terms_subclass(classes, named, source_class if inbound else target_class):
                        links.append(peer)
                        qualifying.setdefault(owner, set()).add(edge)
                records.append(Requirement(
                    owner, _render_expression(source_class), prop, _render_expression(target_class),
                    direction, question, tuple(links),
                ))
        return OntologySnapshot(tuple(matches), facts, tuple(records), qualifying)
    finally:
        if owned:
            active.close()


def _validate_property_signatures(kinds, graph, rdf) -> None:
    signatures: Dict[Tuple[Tuple[str, ...], Tuple[str, ...]], List[str]] = {}
    for prop, kind in kinds.items():
        if "property" not in kind:
            continue
        domains = tuple(sorted({str(value) for value in graph.objects(rdf.URIRef(prop), rdf.RDFS.domain)}))
        ranges = tuple(sorted({str(value) for value in graph.objects(rdf.URIRef(prop), rdf.RDFS.range)}))
        if domains and ranges:
            signatures.setdefault((domains, ranges), []).append(prop)
    duplicates = []
    for (domains, ranges), properties in signatures.items():
        if len(properties) < 2:
            continue
        duplicates.append(
            ", ".join(sorted(properties))
            + " have identical domain and range: domain "
            + ", ".join(domains)
            + "; range "
            + ", ".join(ranges)
        )
    if duplicates:
        raise KnowledgeError("; ".join(sorted(duplicates)))


def build_snapshot(
    root: Path,
    scope_cache: Optional[ScopeCache] = None,
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
) -> OntologySnapshot:
    """Evaluate the complete tree through the cold ontology scope pipeline.

    Args:
        root: Knowledge tree root.
        scope_cache: Retained for caller compatibility. Scope reuse belongs to
            :func:`knowledge_cli.ontology_index.evaluate_ontology`.
        document_cache: Command-scoped lazy document owner.
        contexts: Optional command-scoped ontology context owner.

    Returns:
        The complete runtime ontology snapshot for the knowledge tree.
        Direct assertions require an independently matching explicit pair.
        Each explicit object property with a domain and range in the
        requirement view needs a question for the domain (outbound), range
        (inbound), or both. Multiple domains and ranges are conjunctive.
        Structural children answer outbound only. Logical restrictions
        never create checklist questions.
        Requirements never supply evidence for assertion. Each distinct
        triple preserves all current authored paths, taking precedence over
        derived support. Individual obligations combine evidence across
        supporting files and count once on the authoritative index.

    Raises:
        KnowledgeError: Invalid ontology, ambiguous terms or duplicate
            complete property pairs.
    """
    del scope_cache
    from .catalog import build_catalog
    from .ontology_index import evaluate_ontology

    root = root.resolve()
    catalog = build_catalog(root, document_cache=document_cache)
    return evaluate_ontology(
        root,
        catalog,
        None,
        document_cache,
        contexts,
    ).snapshot


def connection_counts(root: Path, concept: Document) -> Tuple[int, int, int]:
    """Return fully answered properties, open properties and distinct answering links for the owner."""
    return build_snapshot(root).connection_counts(concept.path)
