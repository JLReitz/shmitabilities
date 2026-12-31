"""A requirement can consume an independently established relationship."""

import pytest

from knowledge_cli.catalog import build_catalog
from knowledge_cli.errors import KnowledgeError
from knowledge_cli.index_validation import validate_and_publish
from knowledge_cli.ontology import build_snapshot
from knowledge_cli.ontology_index import evaluate_ontology
from ontology_fixture import concept, prepare
from report_fixture import cli, client, mcp


CLASSES = """
ex:A a owl:Class . ex:B a owl:Class . ex:C a owl:Class . ex:D a owl:Class .
"""
QUESTION = """
ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:p ; owl:someValuesFrom ex:B ] .
"""


@pytest.mark.parametrize("declarations", ["", "; rdfs:domain ex:A", "; rdfs:range ex:B"])
def test_open_question_cannot_supply_a_missing_declaration(tmp_path, declarations):
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    concept(tmp_path / "b.md", ["B"])
    prepare(tmp_path, CLASSES + f"ex:p a owl:ObjectProperty {declarations} .", QUESTION)

    result = build_snapshot(tmp_path)

    assert not any(f.link for f in result.facts)
    assert result.connection_counts(tmp_path / "a.md")[:2] == (0, 0)


def test_requirement_cannot_supply_domain_of_another_property(tmp_path):
    concept(tmp_path / "a.md", ["A"], "[C](c.md)")
    concept(tmp_path / "c.md", ["C"])
    vocabulary = CLASSES + """
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:D ; rdfs:range ex:B .
ex:q a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which q target?' ; rdfs:domain ex:D ; rdfs:range ex:C .
"""
    prepare(tmp_path, vocabulary)
    assert not any(f.link for f in build_snapshot(tmp_path).facts)

    prepare(tmp_path, vocabulary, QUESTION)
    result = build_snapshot(tmp_path)

    assert not any(f.link for f in result.facts)


def test_narrower_assertion_needs_its_own_matching_pair(tmp_path):
    vocabulary = CLASSES + """
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
ex:C rdfs:subClassOf ex:A .
ex:narrow a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which narrow target?' ; rdfs:subPropertyOf ex:p ; rdfs:domain ex:C ; rdfs:range ex:B .
"""
    prepare(tmp_path, vocabulary)
    concept(tmp_path / "b.md", ["B"])
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    broad = build_snapshot(tmp_path)
    narrow_iri = "https://example.org/narrow"
    assert any(
        f.link and f.predicate == "https://example.org/p" for f in broad.facts
    )
    assert not any(f.predicate == narrow_iri for f in broad.facts)

    concept(tmp_path / "c.md", ["C"], "[B](b.md)")
    narrow = build_snapshot(tmp_path)

    narrow_facts = [f for f in narrow.facts if f.predicate == narrow_iri]
    assert len(narrow_facts) == 1
    assert narrow_facts[0].subject == "https://example.org/C"
    assert narrow_facts[0].object == "https://example.org/B"
    assert narrow_facts[0].link and not narrow_facts[0].derived


def test_subproperty_axiom_entails_parent_and_fulfills_requirement(tmp_path):
    vocabulary = CLASSES + """
ex:p a owl:ObjectProperty .
ex:narrow a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which narrow target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
"""
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    concept(tmp_path / "b.md", ["B"])
    prepare(tmp_path, vocabulary, QUESTION)

    without_axiom = build_snapshot(tmp_path)
    parent_iri = "https://example.org/p"
    narrow_iri = "https://example.org/narrow"
    assert any(
        f.link and not f.derived and f.predicate == narrow_iri
        for f in without_axiom.facts
    )
    assert not any(f.predicate == parent_iri for f in without_axiom.facts)
    assert without_axiom.connection_counts(tmp_path / "a.md") == (1, 0, 1)

    prepare(
        tmp_path,
        vocabulary,
        QUESTION,
        inference="ex:narrow rdfs:subPropertyOf ex:p .",
    )
    with_axiom = build_snapshot(tmp_path)

    parent_facts = [f for f in with_axiom.facts if f.predicate == parent_iri]
    assert len(parent_facts) == 1
    assert parent_facts[0].subject == "https://example.org/A"
    assert parent_facts[0].object == "https://example.org/B"
    assert parent_facts[0].derived
    assert parent_facts[0].link == ""
    assert with_axiom.connection_counts(tmp_path / "a.md") == (1, 0, 1)


def test_duplicate_complete_pairs_are_invalid(tmp_path):
    prepare(tmp_path, CLASSES + """
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
ex:q a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which q target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
""")
    concept(tmp_path / "a.md", ["A"])

    with pytest.raises(KnowledgeError):
        build_snapshot(tmp_path)


def _write_document(path, tags, body="", topic_tag=None):
    selector = f"topic_tag: {topic_tag}\n" if topic_tag else ""
    path.write_text(
        "---\n"
        "type: Concept\n"
        f"{selector}"
        "title: Example\n"
        "description: Evidence example.\n"
        f"tags: [{', '.join(tags)}]\n"
        "history:\n"
        "  created: 2026-01-01T00:00:00Z\n"
        "  updates: []\n"
        "---\n"
        f"{body}\n",
        encoding="utf-8",
    )


def _write_fact_tree(root):
    (root / "topic").mkdir(parents=True)
    (root / "index.md").write_text(
        "---\n"
        'knowledge_format_version: "1.0"\n'
        "investment:\n"
        "  consistency:\n"
        "    model: gamma-poisson\n"
        "    time_unit: day\n"
        "    alpha: 1.0\n"
        "    beta: 365.0\n"
        "    horizon: 30.0\n"
        "---\n"
        "# Knowledge\n",
        encoding="utf-8",
    )
    prepare(
        root,
        CLASSES
        + """
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
ex:q a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which q target?' ; rdfs:domain ex:B ; rdfs:range ex:A .
""",
        inference="ex:p owl:inverseOf ex:q .",
    )
    (root / "topic" / "ontology.ttl").write_text(
        "@prefix ex: <https://example.org/> .\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "ex:topic a owl:Class .\n",
        encoding="utf-8",
    )
    _write_document(
        root / "topic" / "index.md",
        ["topic", "A"],
        "Abstract.\n\n---\n\n# Contents\n\n"
        "- [One](<one, rover.md>)\n"
        "- [Two](two.md)\n"
        "- [B](b.md)\n"
        "- [Third](third.md)",
        topic_tag="topic",
    )
    _write_document(root / "topic" / "third.md", ["topic", "A"])
    _write_document(root / "topic" / "b.md", ["topic", "B"], "[A](third.md)")
    _write_document(
        root / "topic" / "one, rover.md",
        ["topic", "A"],
        "[B](b.md)",
    )
    _write_document(root / "topic" / "two.md", ["topic", "A"], "[B](b.md)")


def _published_fact_rows(cli, mcp, root):
    result = cli("ontology", "facts", "--root", str(root))
    assert result.returncode == 0, result.stderr
    text = mcp("knowledge_ontology", {"root": str(root), "report": "facts"})
    assert result.stdout == text
    lines = text.splitlines()
    assert lines[0] == "subject\tpredicate\tobject\tsource\tlink"
    rows = [line.split("\t") for line in lines[1:]]
    assert all(len(row) == 5 for row in rows)
    triples = [(row[0], row[1], row[2]) for row in rows]
    assert len(triples) == len(set(triples))
    return rows


def _fact_rows(rows, subject, predicate, obj):
    return [
        row for row in rows
        if row[0] == subject
        and row[1] == predicate
        and row[2] == obj
    ]


def test_published_fact_display_tracks_authored_and_inferred_support(
    tmp_path,
    cli,
    mcp,
):
    root = tmp_path / "knowledge"
    _write_fact_tree(root)
    parent = "https://example.org/p"
    inverse = "https://example.org/q"
    a = "https://example.org/A"
    b = "https://example.org/B"
    previous = None

    def publish_and_compare():
        nonlocal previous
        current = evaluate_ontology(
            root,
            build_catalog(root),
            previous,
        )
        fresh = build_snapshot(root)
        assert current.snapshot.facts == fresh.facts
        previous = current.snapshots
        outcome = validate_and_publish(root)
        assert outcome.published, outcome.report
        return _published_fact_rows(cli, mcp, root)

    rows = publish_and_compare()
    assert not _fact_rows(rows, a, inverse, b)
    parent_rows = _fact_rows(rows, a, parent, b)
    assert len(parent_rows) == 1
    assert parent_rows[0][3] == "asserted"
    first = "/topic/one, rover.md -> /topic/b.md"
    second = "/topic/two.md -> /topic/b.md"
    assert parent_rows[0][4] in {f"{first}, {second}", f"{second}, {first}"}
    assert publish_and_compare() == rows
    inverse_rows = _fact_rows(rows, b, inverse, a)
    assert len(inverse_rows) == 1
    assert inverse_rows[0][3] == "asserted"
    assert inverse_rows[0][4] == "/topic/b.md -> /topic/third.md"

    _write_document(root / "topic" / "two.md", ["topic", "A"])
    rows = publish_and_compare()
    assert not _fact_rows(rows, a, inverse, b)
    parent_rows = _fact_rows(rows, a, parent, b)
    assert len(parent_rows) == 1
    assert parent_rows[0][3] == "asserted"
    assert parent_rows[0][4] == "/topic/one, rover.md -> /topic/b.md"
    inverse_rows = _fact_rows(rows, b, inverse, a)
    assert len(inverse_rows) == 1
    assert inverse_rows[0][3] == "asserted"
    assert inverse_rows[0][4] == "/topic/b.md -> /topic/third.md"

    _write_document(root / "topic" / "one, rover.md", ["topic", "A"])
    rows = publish_and_compare()
    assert not _fact_rows(rows, a, inverse, b)
    parent_rows = _fact_rows(rows, a, parent, b)
    assert len(parent_rows) == 1
    assert parent_rows[0][3] == "inferred"
    assert parent_rows[0][4] == ""
    inverse_rows = _fact_rows(rows, b, inverse, a)
    assert len(inverse_rows) == 1
    assert inverse_rows[0][3] == "asserted"
    assert inverse_rows[0][4] == "/topic/b.md -> /topic/third.md"

    _write_document(root / "topic" / "b.md", ["topic", "B"])
    rows = publish_and_compare()
    assert not _fact_rows(rows, a, parent, b)
    assert not _fact_rows(rows, b, inverse, a)
    assert not _fact_rows(rows, a, inverse, b)


@pytest.mark.parametrize("signature", ["", "; rdfs:domain ex:A", "; rdfs:range ex:B"])
def test_incomplete_subproperty_does_not_inherit_a_question(tmp_path, signature):
    prepare(tmp_path, CLASSES + f"""
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
ex:q a owl:ObjectProperty ; rdfs:subPropertyOf ex:p {signature} .
ex:C rdfs:subClassOf ex:A .
""")
    concept(tmp_path / "c.md", ["C"])

    result = build_snapshot(tmp_path)

    assert not any(f.predicate in {"https://example.org/p", "https://example.org/q"} for f in result.facts)
    assert result.connection_counts(tmp_path / "c.md") == (0, 1, 0)
    assert result.requirements[0].property == "https://example.org/p"


def test_property_intersections_require_one_target_matching_every_range(tmp_path):
    prepare(tmp_path, CLASSES + """
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A, ex:C ; rdfs:range ex:B, ex:D .
""")
    concept(tmp_path / "a.md", ["A"])
    concept(tmp_path / "both.md", ["A", "C"], "[B](b.md) [D](d.md)")
    concept(tmp_path / "b.md", ["B"])
    concept(tmp_path / "d.md", ["D"])

    partial = build_snapshot(tmp_path)

    assert partial.connection_counts(tmp_path / "a.md") == (0, 0, 0)
    assert partial.connection_counts(tmp_path / "both.md") == (0, 1, 0)

    concept(tmp_path / "b.md", ["B", "D"])
    complete = build_snapshot(tmp_path)

    assert complete.connection_counts(tmp_path / "both.md") == (1, 0, 1)


def test_narrower_restriction_does_not_redefine_property_question(tmp_path):
    prepare(tmp_path, CLASSES + """
ex:C rdfs:subClassOf ex:B .
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
""", QUESTION.replace("someValuesFrom ex:B", "someValuesFrom ex:C"))
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    concept(tmp_path / "b.md", ["B"])

    result = build_snapshot(tmp_path)

    assert result.facts
    assert result.connection_counts(tmp_path / "a.md") == (1, 0, 1)
    assert result.requirements[0].target_class == "https://example.org/B"


def test_signature_change_recomputes_only_current_obligations(tmp_path):
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    concept(tmp_path / "b.md", ["B"])
    previous = None
    for target, counts in [("B", (1, 0, 1)), ("C", (0, 1, 0)), (None, (0, 0, 0))]:
        clause = f"; sk:outbound 'Which target?' ; rdfs:range ex:{target}" if target else ""
        prepare(tmp_path, CLASSES + f"ex:p a owl:ObjectProperty ; rdfs:domain ex:A {clause} .")

        current = evaluate_ontology(tmp_path, build_catalog(tmp_path), previous)

        assert current.snapshot == build_snapshot(tmp_path)
        assert current.snapshot.connection_counts(tmp_path / "a.md") == counts
        previous = current.snapshots


@pytest.mark.parametrize("signature, error", [
    ('; rdfs:domain ex:A ; rdfs:range ex:B ; rdfs:comment "Which B?"', "needs an outbound"),
    ('; rdfs:domain ex:A ; sk:inbound "From where?"', "requires both"),
    ('; rdfs:domain ex:A ; rdfs:range ex:B ; sk:outbound "  "', "nonempty"),
])
def test_invalid_directional_signature_is_rejected(tmp_path, signature, error):
    concept(tmp_path / "a.md", ["A"])
    prepare(tmp_path, CLASSES + f"ex:p a owl:ObjectProperty {signature} .")

    with pytest.raises(KnowledgeError, match=error):
        build_snapshot(tmp_path)


def test_property_needs_each_applicable_direction_across_scopes(tmp_path):
    prepare(tmp_path, CLASSES + """
ex:p a owl:ObjectProperty ; rdfs:domain ex:A ; rdfs:range ex:A ;
    sk:outbound "Which successor?" ; sk:inbound "Which predecessor?" .
""")
    a, b, c = (tmp_path / name for name in ("a.md", "b.md", "c.md"))
    concept(a, ["A"], "[B](b.md)")
    concept(b, ["A"])
    concept(c, ["A"], "[A](a.md)")

    result = build_snapshot(tmp_path)

    assert result.connection_counts(a) == (1, 0, 2)
    assert result.connection_counts(b) == (0, 1, 1)
    assert result.connection_counts(c) == (0, 1, 1)
    assert {(r.question, r.links) for r in result.requirements if r.concept == a} == {
        ("Which successor?", (b,)), ("Which predecessor?", (c,)),
    }


def test_inbound_only_preserves_logical_restriction_without_outbound_question(tmp_path):
    prepare(tmp_path, CLASSES + """
ex:p a owl:ObjectProperty ; rdfs:domain ex:A ; rdfs:range ex:B ;
    sk:inbound "Which source?" .
""", QUESTION)
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    concept(tmp_path / "b.md", ["B"])

    result = build_snapshot(tmp_path)

    assert result.connection_counts(tmp_path / "a.md") == (0, 0, 0)
    assert result.connection_counts(tmp_path / "b.md") == (1, 0, 1)


def test_direction_requires_an_object_property(tmp_path):
    prepare(tmp_path, CLASSES + 'ex:A sk:inbound "Which source?" .')
    concept(tmp_path / "a.md", ["A"])

    with pytest.raises(KnowledgeError, match="needs an object property"):
        build_snapshot(tmp_path)


def test_republication_replaces_question_text_and_direction(tmp_path):
    concept(tmp_path / "a.md", ["A"], "[B](b.md)")
    concept(tmp_path / "b.md", ["B"])
    previous = None
    signature = "ex:p a owl:ObjectProperty ; rdfs:domain ex:A ; rdfs:range ex:B ; "
    for direction, text, owner in [
        ("outbound", "Which target?", "a.md"),
        ("outbound", "Which destination?", "a.md"),
        ("inbound", "Which source?", "b.md"),
    ]:
        prepare(tmp_path, CLASSES + signature + f'sk:{direction} "{text}" .')

        result = evaluate_ontology(tmp_path, build_catalog(tmp_path), previous)

        assert result.snapshot == build_snapshot(tmp_path)
        question, = result.snapshot.requirements
        assert (question.concept, question.direction, question.question) == (tmp_path / owner, direction, text)
        previous = result.snapshots
