"""Check OWL profiles and EL entailment with OWL API and HermiT."""

import os
import tempfile
from pathlib import Path
from typing import Iterable

from .errors import KnowledgeError, OperationalError
from .measurements import measure


def _scope(root: Path, endpoints) -> str:
    root = root.resolve()
    return " -> ".join(str(Path(endpoint).resolve().relative_to(root)) for endpoint in endpoints)


def _classes():
    try:
        import jpype
    except ImportError as exc:
        raise OperationalError("ontology support requires JPype1") from exc
    jar = os.environ.get("SHMIT_OWL_JAR")
    if not jar or not Path(jar).is_file():
        raise OperationalError("SHMIT_OWL_JAR must name the packaged HermiT OWL API JAR")
    try:
        if not jpype.isJVMStarted():
            jpype.startJVM(classpath=[jar])
        return jpype.JClass
    except Exception as exc:
        raise OperationalError(f"cannot start OWL API: {exc}") from exc


def _ontology(graph, context: str):
    classes = _classes()
    try:
        manager = classes("org.semanticweb.owlapi.apibinding.OWLManager").createOWLOntologyManager()
        source_file = classes("java.io.File")
    except Exception as exc:
        raise OperationalError(f"{context}: OWL API runtime is unavailable: {exc}") from exc
    try:
        import rdflib

        if any(graph.triples((None, rdflib.OWL.imports, None))):
            raise KnowledgeError(f"{context}: owl:imports is unsupported")
        if not graph:
            combined = manager.createOntology()
        else:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".ttl", encoding="utf-8") as merged:
                merged.write(graph.serialize(format="turtle"))
                merged.flush()
                combined = manager.loadOntologyFromOntologyDocument(source_file(merged.name))
    except KnowledgeError:
        raise
    except Exception as exc:
        raise KnowledgeError(f"{context}: OWL API cannot load ontology: {exc}") from exc
    return classes, manager, combined


def validate(root: Path, endpoints, views=None) -> None:
    """Check the EL and RL views of the endpoint-scoped module union.

    Args:
        root: Knowledge tree root.
        endpoints: Documents whose effective modules form the checked union.
        views: Optional prepared ``(EL, RL)`` graph pair for that union.
    """
    from .ontology_modules import load_views

    if views is None:
        _, el_graph, rl_graph = load_views(root, endpoints)
    else:
        el_graph, rl_graph = views
    scope = _scope(root, endpoints)
    for role, graph, profile_name in (
        ("EL", el_graph, "OWL2ELProfile"),
        ("RL", rl_graph, "OWL2RLProfile"),
    ):
        with measure("profile_checking", f"{scope} [{role}]"):
            classes, _, ontology = _ontology(graph, f"{root}: {role} view")
            try:
                profile = classes("org.semanticweb.owlapi.profiles." + profile_name)()
                report = profile.checkOntology(ontology)
                if not report.isInProfile():
                    violations = sorted(str(item) for item in report.getViolations())
                    raise KnowledgeError(f"{root}: OWL 2 {role} profile violation: " + "; ".join(violations))
            except KnowledgeError:
                raise
            except Exception as exc:
                raise OperationalError(f"{root}: cannot check OWL 2 {role} profile: {exc}") from exc


class EntailmentSession:
    """Reuse one EL reasoner for class and filler subsumption.

    The owner calls :meth:`close` once at the command boundary. Normalized
    class, expression, and term-query results are cached on the session.
    Construction disposes the reasoner if consistency checking fails.
    """

    def __init__(self, root: Path, endpoints, el_graph=None):
        from .ontology_modules import load_views

        if el_graph is None:
            _, el_graph, _ = load_views(root, endpoints)
        self.scope = _scope(root, endpoints)
        self._queries = {}
        self._closed = False
        with measure("hermit_construction", self.scope):
            self.classes, manager, ontology = _ontology(el_graph, f"{root}: EL view")
            try:
                self.factory = manager.getOWLDataFactory()
                self.iri = self.classes("org.semanticweb.owlapi.model.IRI")
            except Exception as exc:
                raise OperationalError(f"{root}: cannot prepare EL reasoner: {exc}") from exc
            try:
                self.reasoner = self.classes("org.semanticweb.HermiT.ReasonerFactory")().createReasoner(ontology)
                try:
                    if not self.reasoner.isConsistent():
                        raise KnowledgeError(f"{root}: inconsistent EL ontology view")
                except BaseException:
                    self.reasoner.dispose()
                    self.reasoner = None
                    raise
            except KnowledgeError:
                raise
            except Exception as exc:
                raise OperationalError(f"cannot start EL reasoner: {exc}") from exc

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        """Dispose the reasoner once, including after an interrupted command."""
        if self._closed:
            return
        self._closed = True
        if self.reasoner is not None:
            self.reasoner.dispose()

    def _entailed(self, axiom) -> bool:
        with measure("hermit_query", self.scope):
            return bool(self.reasoner.isEntailed(axiom))

    def _cached(self, key, check):
        stored = self._queries.get(key)
        if stored is not None:
            return stored
        result = check()
        self._queries[key] = result
        return result

    def class_expression(self, item):
        if isinstance(item, str):
            return self.factory.getOWLClass(self.iri.create(item))
        kind = item[0]
        if kind == "and":
            expressions = self.classes("java.util.HashSet")()
            for member in item[1]:
                expressions.add(self.class_expression(member))
            return self.factory.getOWLObjectIntersectionOf(expressions)
        if kind == "some":
            prop = self.factory.getOWLObjectProperty(self.iri.create(item[1]))
            return self.factory.getOWLObjectSomeValuesFrom(prop, self.class_expression(item[2]))
        if kind == "one":
            individual = self.factory.getOWLNamedIndividual(self.iri.create(item[1]))
            return self.factory.getOWLObjectOneOf(individual)
        raise KnowledgeError(f"unsupported EL expression: {item}")

    def expression_subclass(self, child_expr, parent_expr) -> bool:
        """Check whether a target satisfying one filler satisfies another."""
        key = ("expression", child_expr, parent_expr)
        try:
            return self._cached(
                key,
                lambda: self._entailed(
                    self.factory.getOWLSubClassOfAxiom(
                        self.class_expression(child_expr),
                        self.class_expression(parent_expr),
                    )
                ),
            )
        except KnowledgeError:
            raise
        except Exception as exc:
            raise OperationalError(f"EL filler subsumption check failed: {exc}") from exc

    def subclass(self, child_iri: str, parent_iri: str) -> bool:
        key = ("class", child_iri, parent_iri)
        try:
            return self._cached(
                key,
                lambda: self._entailed(
                    self.factory.getOWLSubClassOfAxiom(
                        self.factory.getOWLClass(self.iri.create(child_iri)),
                        self.factory.getOWLClass(self.iri.create(parent_iri)),
                    )
                ),
            )
        except KnowledgeError:
            raise
        except Exception as exc:
            raise OperationalError(f"EL class subsumption check failed: {exc}") from exc

    def all_classes_subclass(self, child_iris: Iterable[str], parent_expr) -> bool:
        """Test whether known classes imply a class expression."""
        names = tuple(sorted(set(child_iris)))
        if not names:
            return False
        key = ("classes", names, parent_expr)
        try:
            return self._cached(
                key,
                lambda: self._entailed(
                    self.factory.getOWLSubClassOfAxiom(
                        self.class_expression(("and", names)),
                        self.class_expression(parent_expr),
                    )
                ),
            )
        except KnowledgeError:
            raise
        except Exception as exc:
            raise OperationalError(f"EL class conjunction check failed: {exc}") from exc

    def all_terms_subclass(self, child_iris: Iterable[str], individual_iris: Iterable[str], parent_expr) -> bool:
        """Test classes and matched individual identities against a filler."""
        names = tuple(sorted(set(child_iris)))
        individuals = tuple(sorted(set(individual_iris)))
        if names and self.all_classes_subclass(names, parent_expr):
            return True
        key = ("terms", names, individuals, parent_expr)
        try:
            return self._cached(
                key,
                lambda: self._terms_qualify(names, individuals, parent_expr),
            )
        except KnowledgeError:
            raise
        except Exception as exc:
            raise OperationalError(f"EL individual qualification failed: {exc}") from exc

    def _terms_qualify(self, names, individuals, parent_expr) -> bool:
        parent = self.class_expression(parent_expr)
        for individual_iri in individuals:
            parts = names + (("one", individual_iri),)
            child = self.class_expression(("and", parts))
            if self._entailed(self.factory.getOWLSubClassOfAxiom(child, parent)):
                return True
        return False


def subclass(root: Path, child_iri: str, parent_iri: str, endpoints) -> bool:
    """Test named-class subsumption in the EL role ontology."""
    with EntailmentSession(root, endpoints) as session:
        return session.subclass(child_iri, parent_iri)
