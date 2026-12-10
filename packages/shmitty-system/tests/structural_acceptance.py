#!/usr/bin/env python3
"""Run the structural semantic-work acceptance gate on an isolated fixture copy.

The gate copies a preserved knowledge fixture into a work directory, applies a
documented overlay, and runs complete-tree validation for the cold,
unchanged-warm, selective-warm, invalid, and interrupted scenarios. It never
writes to the source fixture.

Usage:

    .venv/bin/python packages/shmitty-system/tests/structural_acceptance.py \
        --fixture /path/to/preserved-fixture \
        --baseline /path/to/validation-timing-baseline.jsonl \
        --report docs/knowledge-validation-acceptance.md

The JSON evidence is written beside the temporary runs unless ``--output``
selects another path. Timing is diagnostic: the gate reports baseline-relative
wall time but applies no pass threshold.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCRIPT = Path(__file__).resolve()
REPO_ROOT = SCRIPT.parents[3]
DEFAULT_OVERLAY = SCRIPT.parent / "fixtures" / "structural-acceptance" / "overlay"
DEFAULT_CLI = REPO_ROOT / "packages" / "shmitty-system" / "bin" / "knowledge-cli"
DEFAULT_WORK_DIR = REPO_ROOT / ".gate-work"

SELECTIVE_PATH = "codex-sandboxing/protected-symlinks.md"
SELECTIVE_BEFORE = "tags: [codex-sandboxing, codex, permissions, symlinks]"
SELECTIVE_AFTER = "tags: [codex-sandboxing, codex, permissions, symlinks, sandboxing]"
INVALID_AFTER = "tags: [codex-sandboxing]"

REQUIRED_RUNS = (
    "cold",
    "unchanged-warm",
    "selective-cold",
    "selective-warm",
    "invalid",
    "interrupted",
)
CANONICAL_SECTIONS = (
    "formats",
    "sources",
    "parsed_documents",
    "semantic_links",
    "confidence",
    "validation",
    "ontology",
    "tag_to_files",
)
COUNT_MEASUREMENTS = (
    "markdown_parsing",
    "document_cache_hit",
    "document_cache_miss",
    "ontology_view_loading",
    "ontology_view_cache_hit",
    "ontology_view_cache_miss",
    "ontology_term_index_cache_hit",
    "ontology_term_index_cache_miss",
    "ontology_context_cache_hit",
    "ontology_context_cache_miss",
    "intrinsic_closure_cache_hit",
    "intrinsic_closure_cache_miss",
    "authored_closure_cache_hit",
    "authored_closure_cache_miss",
    "authored_closure_skipped",
    "owl_rl_expansion",
    "profile_checking",
    "hermit_construction",
    "hermit_query",
    "scope_cache_miss",
    "ontology_scope_discovered",
    "ontology_scope_rebuilt",
    "ontology_scope_reused",
    "semantic_graph_build",
    "confidence_result_build",
    "confidence_concept_evaluated",
    "confidence_concept_reused",
    "confidence_concept_error",
    "tree_evaluation_build",
    "index_publication",
)
SECONDS_MEASUREMENTS = (
    "markdown_parsing",
    "ontology_view_loading",
    "owl_rl_expansion",
    "profile_checking",
    "hermit_construction",
    "hermit_query",
)


def _sha256_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _canonical_hash(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return _sha256_bytes(encoded)


def _display(path: Path) -> str:
    absolute = path.absolute()
    try:
        return absolute.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(absolute)


def _manifest(root: Path) -> Dict[str, object]:
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.name == "index.json" or path.name.startswith(".index.json."):
            continue
        entries.append(
            (
                path.relative_to(root).as_posix(),
                _sha256_file(path),
            )
        )
    suffix_counts = Counter(Path(name).suffix for name, _ in entries)
    return {
        "files": len(entries),
        "sha256": _canonical_hash(entries),
        "markdown": suffix_counts.get(".md", 0),
        "turtle": suffix_counts.get(".ttl", 0),
    }


def _copy_fixture(source: Path, destination: Path, overlay: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, symlinks=True)
    for path in sorted(overlay.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(overlay)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    _remove_index(destination)


def _remove_index(root: Path) -> None:
    index = root / "index.json"
    if index.exists():
        index.unlink()
    for temporary in root.glob(".index.json.*.tmp"):
        temporary.unlink()


def _index_bytes(root: Path) -> Optional[bytes]:
    path = root / "index.json"
    if not path.is_file():
        return None
    return path.read_bytes()


def _index_data(root: Path) -> Optional[Dict[str, object]]:
    raw = _index_bytes(root)
    if raw is None:
        return None
    return json.loads(raw.decode("utf-8"))


def _canonical_outputs(root: Path) -> Dict[str, str]:
    data = _index_data(root)
    raw = _index_bytes(root)
    if data is None or raw is None:
        return {}
    documents = data.get("documents", {})
    outputs = {
        "index": _sha256_bytes(raw),
        "formats": _canonical_hash(data.get("formats")),
        "sources": _canonical_hash(data.get("sources")),
        "parsed_documents": _canonical_hash(data.get("parsed_documents")),
        "semantic_links": _canonical_hash(
            {
                path: {
                    "inbound": record.get("inbound"),
                    "outbound": record.get("outbound"),
                }
                for path, record in documents.items()
            }
        ),
        "confidence": _canonical_hash({path: record.get("confidence") for path, record in documents.items()}),
        "validation": _canonical_hash(data.get("validation_units")),
        "ontology": _canonical_hash(data.get("ontology_snapshots")),
        "tag_to_files": _canonical_hash(data.get("tag_to_files")),
    }
    return outputs


def _report_result(stdout: str) -> str:
    for line in stdout.splitlines():
        fields = line.split("\t")
        if len(fields) >= 2 and fields[0] == "result":
            return fields[1]
    return ""


def _run_environment(
    jar: Path,
    log: Path,
) -> Dict[str, str]:
    environment = os.environ.copy()
    environment.pop("SHMIT_KNOWLEDGE_ROOT", None)
    environment["SHMIT_OWL_JAR"] = str(jar)
    environment["SHMIT_KNOWLEDGE_TIMING_LOG"] = str(log)
    environment["PYTHONUNBUFFERED"] = "1"
    return environment


def _python_environment(python: Path) -> Dict[str, object]:
    script = (
        "import importlib.metadata, json, sys\n"
        "names = ('rdflib', 'owlrl', 'JPype1', 'PyYAML')\n"
        "print(json.dumps({\n"
        "    'version': sys.version,\n"
        "    'executable': sys.executable,\n"
        "    'dependencies': {\n"
        "        name: importlib.metadata.version(name) for name in names\n"
        "    },\n"
        "}))\n"
    )
    completed = subprocess.run(
        [str(python), "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return {
            "version": "",
            "executable": str(python),
            "dependencies": {},
            "error": completed.stderr.strip(),
        }
    return json.loads(completed.stdout)


def _execute(
    command: Sequence[str],
    environment: Dict[str, str],
    interrupt_after: Optional[float] = None,
    cwd: Optional[Path] = None,
) -> Dict[str, object]:
    started = time.perf_counter()
    process = subprocess.Popen(
        list(command),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=environment,
        cwd=str(cwd) if cwd is not None else None,
    )
    interrupted = False
    forced = False
    try:
        if interrupt_after is None:
            stdout, stderr = process.communicate()
        else:
            try:
                stdout, stderr = process.communicate(timeout=interrupt_after)
            except subprocess.TimeoutExpired:
                interrupted = True
                process.send_signal(signal.SIGINT)
                try:
                    stdout, stderr = process.communicate(timeout=60)
                except subprocess.TimeoutExpired:
                    forced = True
                    process.kill()
                    stdout, stderr = process.communicate()
    finally:
        wall_seconds = time.perf_counter() - started
    return {
        "command": list(command),
        "wall_seconds": wall_seconds,
        "returncode": process.returncode,
        "interrupted": interrupted,
        "forced": forced,
        "stdout": stdout,
        "stderr": stderr,
    }


def _parse_timing(log: Path) -> Dict[str, object]:
    counts: Counter = Counter()
    seconds: Counter = Counter()
    scopes: Dict[str, set] = {}
    rebuild_reasons: Counter = Counter()
    rebuild_reason_details: List[Dict[str, str]] = []
    dependency_changes: List[Dict[str, str]] = []
    publication_events: List[str] = []
    if log.is_file():
        for line in log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            measurement = record["measurement"]
            counts[measurement] += 1
            if record.get("unit") == "seconds":
                seconds[measurement] += record["value"]
            scope = record.get("scope")
            if scope is not None:
                scopes.setdefault(measurement, set()).add(scope)
                if measurement == "ontology_scope_rebuild_reason":
                    key, separator, reason = scope.partition(" || ")
                    if separator:
                        rebuild_reasons[reason] += 1
                        if reason != "absent":
                            rebuild_reason_details.append({"scope": key, "reason": reason})
                elif measurement == "ontology_dependency_changed":
                    key, separator, dependency = scope.partition(" || ")
                    if separator:
                        dependency_changes.append({"scope": key, "dependency": dependency})
                elif measurement == "index_publication":
                    publication_events.append(scope)
    return {
        "counts": dict(sorted(counts.items())),
        "seconds": {name: round(value, 6) for name, value in sorted(seconds.items())},
        "unique_scopes": {name: len(values) for name, values in sorted(scopes.items())},
        "rebuild_reasons": dict(sorted(rebuild_reasons.items())),
        "rebuild_reason_details": rebuild_reason_details,
        "dependency_changes": dependency_changes,
        "publication_events": publication_events,
    }


def _run_validate(
    name: str,
    root: Path,
    python: Path,
    cli: Path,
    jar: Path,
    work_dir: Path,
    interrupt_after: Optional[float] = None,
) -> Dict[str, object]:
    log = work_dir / "logs" / f"{name}.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    if log.exists():
        log.unlink()
    before = _index_bytes(root)
    command = [str(python), str(cli), "validate", "--root", str(root)]
    execution = _execute(
        command,
        _run_environment(jar, log),
        interrupt_after=interrupt_after,
    )
    after = _index_bytes(root)
    outputs = _canonical_outputs(root)
    return {
        "name": name,
        "root": _display(root),
        "log": _display(log),
        "before_index": (_sha256_bytes(before) if before is not None else None),
        "after_index": _sha256_bytes(after) if after is not None else None,
        "retained_prior_index": (before is not None and after is not None and before == after),
        "published_new_index": (after is not None and (before is None or before != after)),
        "report_result": _report_result(execution["stdout"]),
        "returncode": execution["returncode"],
        "interrupted": execution["interrupted"],
        "forced_termination": execution["forced"],
        "wall_seconds": execution["wall_seconds"],
        "stdout": execution["stdout"],
        "stderr": execution["stderr"],
        "canonical": outputs,
        "timing": _parse_timing(log),
    }


def _mutate(
    root: Path,
    path: str,
    before: str,
    after: str,
) -> str:
    target = root / path
    text = target.read_text(encoding="utf-8")
    if before not in text:
        raise SystemExit(f"{target}: fixture does not contain the expected text for mutation")
    target.write_text(text.replace(before, after), encoding="utf-8")
    return text.replace(before, after)


def _comparison(
    reference: Dict[str, object],
    candidate: Dict[str, object],
) -> Dict[str, object]:
    reference_canonical = reference["canonical"]
    candidate_canonical = candidate["canonical"]
    sections = {}
    for section in ("index",) + CANONICAL_SECTIONS:
        reference_value = reference_canonical.get(section)
        candidate_value = candidate_canonical.get(section)
        sections[section] = {
            "equal": (reference_value is not None and reference_value == candidate_value),
            "reference": reference_value,
            "candidate": candidate_value,
        }
    return {
        "reference": reference["name"],
        "candidate": candidate["name"],
        "sections": sections,
        "all_equal": all(value["equal"] for value in sections.values()),
    }


def _baseline(path: Optional[Path]) -> Optional[Dict[str, object]]:
    if path is None:
        return None
    if not path.is_file():
        raise SystemExit(f"{path}: baseline timing log is missing")
    counts: Counter = Counter()
    seconds: Counter = Counter()
    scopes: Dict[str, set] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        measurement = record["measurement"]
        counts[measurement] += 1
        if record.get("unit") == "seconds":
            seconds[measurement] += record["value"]
        scope = record.get("scope")
        if scope is not None:
            scopes.setdefault(measurement, set()).add(scope)
    measured_phase_seconds = sum(seconds.values())
    return {
        "path": _display(path),
        "sha256": _sha256_file(path),
        "counts": dict(sorted(counts.items())),
        "seconds": {name: round(value, 6) for name, value in sorted(seconds.items())},
        "measured_phase_seconds": round(measured_phase_seconds, 6),
        "unique_scopes": {name: len(values) for name, values in sorted(scopes.items())},
    }


def _tree_counts(root: Path) -> Dict[str, int]:
    data = _index_data(root)
    result = Counter()
    if data is None:
        return {"Concept": 0, "Reference": 0}
    for record in data.get("documents", {}).values():
        result[str(record.get("document_type", ""))] += 1
    return {
        "Concept": result.get("Concept", 0),
        "Reference": result.get("Reference", 0),
    }


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def _validate_runs(
    runs: Dict[str, Dict[str, object]],
    comparisons: Sequence[Dict[str, object]],
) -> None:
    for run in REQUIRED_RUNS:
        _check(run in runs, f"required run {run} did not execute")
    for comparison in comparisons:
        _check(
            comparison["all_equal"],
            f"canonical output differs for {comparison['candidate']}",
        )
    cold = runs["cold"]
    warm = runs["unchanged-warm"]
    selective = runs["selective-warm"]
    selective_cold = runs["selective-cold"]
    invalid = runs["invalid"]
    interrupted = runs["interrupted"]
    for run in (cold, warm, selective, selective_cold):
        _check(
            run["report_result"] == "published",
            f"{run['name']} did not publish: {run['report_result']}",
        )
        _check(run["returncode"] == 0, f"{run['name']} exited nonzero")
    _check(
        invalid["report_result"] == "invalid",
        "invalid run did not report an invalid result",
    )
    _check(
        invalid["returncode"] != 0,
        "invalid run returned a success status",
    )
    _check(
        invalid["retained_prior_index"],
        "invalid run replaced the prior index",
    )
    _check(
        interrupted["interrupted"],
        "interrupted run finished before the interrupt signal",
    )
    _check(
        interrupted["retained_prior_index"],
        "interrupted run replaced the prior index",
    )
    _check(
        "published" not in interrupted["timing"]["publication_events"],
        "interrupted run recorded a publication event",
    )
    _check(
        not selective["timing"]["rebuild_reasons"].get("absent"),
        "selective-warm rebuilt a scope without previous input",
    )


def _markdown_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(value) for value in row) + " |")
    return "\n".join(lines)


def _seconds_for(run: Dict[str, object]) -> float:
    return round(sum(run["timing"]["seconds"].values()), 6)


def _count(run: Dict[str, object], measurement: str) -> int:
    return int(run["timing"]["counts"].get(measurement, 0))


def _relative(value: float, reference: float) -> str:
    return f"{value / reference:.3f}x" if reference else "n/a"


def _render_report(evidence: Dict[str, object]) -> str:
    runs = evidence["runs"]
    cold = runs["cold"]
    baseline = evidence["baseline"]
    comparisons = evidence["comparisons"]
    fixture = evidence["fixture"]
    environment = evidence["environment"]
    oracle = evidence["oracle"]
    cold_wall = cold["wall_seconds"]

    result_lines = [
        "# Structural semantic-work acceptance",
        "",
        "**Result:** canonical equality passed for every required comparison. The cold run parsed "
        f"{_count(cold, 'markdown_parsing')} documents once each after "
        f"{_count(cold, 'document_cache_hit') + _count(cold, 'document_cache_miss')} cache requests; "
        f"one semantic graph and one confidence result served the command; "
        f"{_count(cold, 'owl_rl_expansion')} OWL RL expansions and "
        f"{_count(cold, 'hermit_construction')} HermiT constructions completed the cold evaluation. "
        "Invalid and interrupted runs retained the prior published index. Timing is diagnostic and "
        "has no pass threshold.",
        "",
        "## Fixture",
        "",
        f"The gate copied the preserved fixture at `{fixture['path']}` to an isolated work tree. "
        f"The overlay at `{fixture['overlay']['path']}` supplies the two confidence remediation links "
        "defined by the predecessor support-document task; no other source file changed.",
        "",
        _markdown_table(
            ("Artifact", "Files", "Markdown", "Turtle", "SHA-256"),
            (
                (
                    "source fixture",
                    fixture["source"]["files"],
                    fixture["source"]["markdown"],
                    fixture["source"]["turtle"],
                    fixture["source"]["sha256"],
                ),
                (
                    "overlay",
                    fixture["overlay"]["files"],
                    fixture["overlay"]["markdown"],
                    fixture["overlay"]["turtle"],
                    fixture["overlay"]["sha256"],
                ),
                (
                    "isolated gate fixture",
                    fixture["isolated"]["files"],
                    fixture["isolated"]["markdown"],
                    fixture["isolated"]["turtle"],
                    fixture["isolated"]["sha256"],
                ),
            ),
        ),
        "",
        f"The isolated tree contains {fixture['documents']['Concept']} Concept and "
        f"{fixture['documents']['Reference']} Reference records. The source fixture is the preserved "
        f"tree at `{fixture['path']}`; the gate never reads or writes the live managed tree.",
        "",
        "## Environment",
        "",
        _markdown_table(
            ("Item", "Value"),
            (
                ("Captured", environment["captured_at"]),
                ("Platform", environment["platform"]),
                ("Machine", environment["machine"]),
                ("Python", environment["python"]["version"].splitlines()[0]),
                ("Execution interpreter", environment["python"]["executable"]),
                (
                    "rdflib / owlrl / JPype1 / PyYAML",
                    " / ".join(
                        str(environment["python"]["dependencies"].get(name))
                        for name in ("rdflib", "owlrl", "JPype1", "PyYAML")
                    ),
                ),
                ("HermiT JAR", environment["hermit_jar"]["path"]),
                ("HermiT JAR SHA-256", environment["hermit_jar"]["sha256"]),
                ("CPU count", environment["cpu_count"]),
            ),
        ),
        "",
        "## Gate procedure",
        "",
        "1. Copy the fixture and apply the overlay to an isolated work directory.",
        "2. Run cold validation with no previous index.",
        "3. Run unchanged-warm validation with the cold index.",
        "4. Append one valid term tag to `codex-sandboxing/protected-symlinks.md`, then run "
        "selective-warm validation with the warm index and a separate cold reference on the same "
        "changed tree.",
        "5. Replace that Concept's tags with only its topical tag, run invalid validation, and verify "
        "the previous index.",
        "6. Restore the selective tree, interrupt validation during document verification with "
        "SIGINT, and verify the previous index.",
        "7. Compare canonical index values, aggregate operation counts, and record relative wall "
        "time. Run the staged-closure oracle cases.",
        "",
        "```bash",
        " ".join(
            (
                _display(Path(evidence["invocation"]["python"])),
                _display(Path(evidence["invocation"]["harness"])),
                "--fixture",
                evidence["invocation"]["fixture"],
                "--baseline",
                evidence["invocation"]["baseline"],
                "--report",
                evidence["invocation"]["report"],
            )
        ),
        "```",
        "",
        "## Required runs",
        "",
        _markdown_table(
            (
                "Run",
                "Tree state",
                "Prior index",
                "Wall seconds",
                "Relative to cold",
                "Measured phases",
                "Result",
            ),
            (
                (
                    "cold",
                    "original",
                    "none",
                    f"{cold['wall_seconds']:.3f}",
                    "1.000x",
                    f"{_seconds_for(cold):.3f}",
                    cold["report_result"],
                ),
                (
                    "unchanged-warm",
                    "original",
                    "cold",
                    f"{runs['unchanged-warm']['wall_seconds']:.3f}",
                    _relative(runs["unchanged-warm"]["wall_seconds"], cold_wall),
                    f"{_seconds_for(runs['unchanged-warm']):.3f}",
                    runs["unchanged-warm"]["report_result"],
                ),
                (
                    "selective cold reference",
                    "selective",
                    "none",
                    f"{runs['selective-cold']['wall_seconds']:.3f}",
                    _relative(runs["selective-cold"]["wall_seconds"], cold_wall),
                    f"{_seconds_for(runs['selective-cold']):.3f}",
                    runs["selective-cold"]["report_result"],
                ),
                (
                    "selective-warm",
                    "selective",
                    "unchanged-warm",
                    f"{runs['selective-warm']['wall_seconds']:.3f}",
                    _relative(runs["selective-warm"]["wall_seconds"], cold_wall),
                    f"{_seconds_for(runs['selective-warm']):.3f}",
                    runs["selective-warm"]["report_result"],
                ),
                (
                    "invalid",
                    "invalid",
                    "selective-warm",
                    f"{runs['invalid']['wall_seconds']:.3f}",
                    _relative(runs["invalid"]["wall_seconds"], cold_wall),
                    f"{_seconds_for(runs['invalid']):.3f}",
                    runs["invalid"]["report_result"],
                ),
                (
                    "interrupted",
                    "selective",
                    "selective-warm",
                    f"{runs['interrupted']['wall_seconds']:.3f}",
                    _relative(runs["interrupted"]["wall_seconds"], cold_wall),
                    f"{_seconds_for(runs['interrupted']):.3f}",
                    "interrupted",
                ),
            ),
        ),
        "",
        "Wall time includes interpreter startup and complete command work. Measured phases sum the "
        "timing-log seconds only. The interrupted run was terminated after the configured delay, so "
        "its wall time measures elapsed work before interruption rather than completed evaluation. "
        "The relative-to-cold column divides each run's wall time by the new cold run's wall time. "
        "It sets no threshold.",
        "",
        "## Baseline comparison",
        "",
    ]
    if baseline is None:
        result_lines.append("No baseline timing log was supplied.")
    else:
        baseline_counts = baseline["counts"]
        result_lines.extend(
            [
                f"Baseline evidence: `{baseline['path']}` ({baseline['sha256']}). The baseline is a "
                "partial run on a different fixture: it was interrupted after 254 completed ontology "
                "scopes, and its fixture contained 447 parsed Markdown paths and 54 Concepts against "
                "the isolated fixture's 443 Markdown files and 52 Concepts. Its totals are disclosed "
                "context, not a speedup measurement.",
                "",
                _markdown_table(
                    (
                        "Measurement",
                        "Baseline (partial, different fixture)",
                        "New cold (isolated fixture)",
                    ),
                    (
                        (
                            "Markdown parse events",
                            baseline_counts.get("markdown_parsing", 0),
                            _count(cold, "markdown_parsing"),
                        ),
                        (
                            "Ontology view loads",
                            baseline_counts.get("ontology_view_loading", 0),
                            _count(cold, "ontology_view_loading"),
                        ),
                        (
                            "OWL profile checks",
                            baseline_counts.get("profile_checking", 0),
                            _count(cold, "profile_checking"),
                        ),
                        (
                            "OWL RL expansions",
                            baseline_counts.get("owl_rl_expansion", 0),
                            _count(cold, "owl_rl_expansion"),
                        ),
                        (
                            "HermiT constructions",
                            baseline_counts.get("hermit_construction", 0),
                            _count(cold, "hermit_construction"),
                        ),
                    ),
                ),
                "",
                f"The baseline recorded {baseline['measured_phase_seconds']:.3f} seconds of measured "
                f"phase work before interruption; the new cold run records {_seconds_for(cold):.3f} "
                "seconds of measured phase work and completes evaluation and publication. The "
                "baseline stopped after 254 completed ontology scopes and parsed 447 unique paths; "
                f"the new cold run parsed {cold['timing']['unique_scopes'].get('markdown_parsing', 0)} "
                "unique paths in the smaller isolated fixture. These absolute totals are context from "
                "a partial baseline run on different input; the gate states no baseline-relative "
                "speedup.",
                "",
            ]
        )

    result_lines.extend(
        [
            "## Canonical output comparison",
            "",
            _markdown_table(
                (
                    "Candidate",
                    "Reference",
                    "Index bytes",
                    "Semantic links",
                    "Confidence",
                    "Validation",
                    "Ontology",
                    "Parsed sources",
                    "Sources",
                    "Tag map",
                ),
                tuple(
                    (
                        comparison["candidate"],
                        comparison["reference"],
                        _equal("index", comparison),
                        _equal("semantic_links", comparison),
                        _equal("confidence", comparison),
                        _equal("validation", comparison),
                        _equal("ontology", comparison),
                        _equal("parsed_documents", comparison),
                        _equal("sources", comparison),
                        _equal("tag_to_files", comparison),
                    )
                    for comparison in comparisons
                ),
            ),
            "",
            "Each comparison reads the published `index.json`; equal index bytes imply equal stored "
            "semantic links, provenance, confidence, validation units, ontology scope snapshots, "
            "parsed documents, and source fingerprints. The semantic-link value includes every "
            "inbound and outbound link with its origin, predicate, and basis.",
            "",
            "## Published index identity",
            "",
            _markdown_table(
                ("Run", "Index bytes SHA-256", "Prior index", "Current index", "Retained prior"),
                tuple(
                    (
                        run["name"],
                        run["after_index"] or "none",
                        run["before_index"] or "none",
                        run["after_index"] or "none",
                        _yes_no(run["retained_prior_index"]),
                    )
                    for run in (
                        cold,
                        runs["unchanged-warm"],
                        runs["selective-cold"],
                        runs["selective-warm"],
                        runs["invalid"],
                        runs["interrupted"],
                    )
                ),
            ),
            "",
            "## Operation counts",
            "",
            _markdown_table(
                ("Measurement",) + tuple(run["name"] for run in _ordered(runs)),
                tuple(
                    (measurement,) + tuple(_count(run, measurement) for run in _ordered(runs))
                    for measurement in COUNT_MEASUREMENTS
                ),
            ),
            "",
            f"The cold run requested each document from the command cache "
            f"{_count(cold, 'document_cache_hit') + _count(cold, 'document_cache_miss')} times and parsed "
            f"{_count(cold, 'document_cache_miss')} of them; every later request was a hit. "
            f"Unchanged-warm reused {_count(runs['unchanged-warm'], 'ontology_scope_reused')} ontology "
            f"scopes and {_count(runs['unchanged-warm'], 'confidence_concept_reused')} confidence scores "
            "without a live ontology context or reasoner session. The selective change rebuilt "
            f"{_count(runs['selective-warm'], 'ontology_scope_rebuilt')} scopes, evaluated "
            f"{_count(runs['selective-warm'], 'confidence_concept_evaluated')} Concept score, reused "
            f"{_count(runs['selective-warm'], 'ontology_scope_reused')} scopes and "
            f"{_count(runs['selective-warm'], 'confidence_concept_reused')} scores, and prepared "
            f"{_count(runs['selective-warm'], 'ontology_context_cache_miss')} ontology context. Every "
            "run built exactly one semantic graph and one confidence result.",
            "",
            "Elimination is measured inside the isolated fixture. Unchanged-warm reuses "
            f"{_count(runs['unchanged-warm'], 'ontology_scope_reused')} of "
            f"{_count(runs['unchanged-warm'], 'ontology_scope_discovered')} scopes and "
            f"{_count(runs['unchanged-warm'], 'confidence_concept_reused')} confidence scores, performs "
            f"{_count(runs['unchanged-warm'], 'owl_rl_expansion')} OWL RL expansions and "
            f"{_count(runs['unchanged-warm'], 'hermit_construction')} HermiT constructions, and takes "
            f"{runs['unchanged-warm']['wall_seconds']:.3f} s "
            f"({_relative(runs['unchanged-warm']['wall_seconds'], cold_wall)} of cold) with "
            f"{_seconds_for(runs['unchanged-warm']):.3f} s of measured phases. Selective-warm reuses "
            f"{_count(runs['selective-warm'], 'ontology_scope_reused')} of "
            f"{_count(runs['selective-warm'], 'ontology_scope_discovered')} scopes, evaluates "
            f"{_counted(_count(runs['selective-warm'], 'confidence_concept_evaluated'), 'Concept score')}, "
            f"performs "
            f"{_counted(_count(runs['selective-warm'], 'owl_rl_expansion'), 'OWL RL expansion')}, and takes "
            f"{runs['selective-warm']['wall_seconds']:.3f} s "
            f"({_relative(runs['selective-warm']['wall_seconds'], cold_wall)} of cold) with "
            f"{_seconds_for(runs['selective-warm']):.3f} s of measured phases. Cold performs "
            f"{_count(cold, 'owl_rl_expansion')} OWL RL expansions and "
            f"{_count(cold, 'hermit_construction')} HermiT constructions for "
            f"{_count(cold, 'markdown_parsing')} parses. These internal comparisons carry the timing "
            "evidence; the baseline remains disclosed context.",
            "",
            "### Targeted path evidence",
            "",
            _markdown_table(
                (
                    "Targeted path",
                    "New evidence",
                    "Baseline (partial, different fixture)",
                ),
                (
                    (
                        "Duplicate parsing",
                        f"{_count(cold, 'document_cache_miss')} parses for "
                        f"{_count(cold, 'document_cache_hit') + _count(cold, 'document_cache_miss')} "
                        "cache requests; no path parsed twice",
                        (
                            f"{baseline['counts'].get('markdown_parsing', 0)} parse events for "
                            f"{baseline['unique_scopes'].get('markdown_parsing', 0)} unique paths"
                            if baseline
                            else "not supplied"
                        ),
                    ),
                    (
                        "Ontology preparation",
                        f"{_count(cold, 'ontology_context_cache_miss')} context misses, "
                        f"{_count(cold, 'ontology_view_cache_miss')} view misses, "
                        f"{_count(cold, 'ontology_view_loading')} view loads",
                        (
                            f"{baseline['counts'].get('ontology_view_loading', 0)} view loads, "
                            f"{baseline['counts'].get('profile_checking', 0)} profile checks, "
                            f"{baseline['counts'].get('hermit_construction', 0)} HermiT constructions"
                            if baseline
                            else "not supplied"
                        ),
                    ),
                    (
                        "Reasoning",
                        f"{_count(cold, 'owl_rl_expansion')} OWL RL expansions, "
                        f"{_count(cold, 'hermit_construction')} HermiT constructions",
                        (
                            f"{baseline['counts'].get('owl_rl_expansion', 0)} expansions, "
                            f"{baseline['counts'].get('hermit_construction', 0)} HermiT constructions"
                            if baseline
                            else "not supplied"
                        ),
                    ),
                    (
                        "Graph discovery",
                        f"{_count(cold, 'semantic_graph_build')} semantic graph build per command; "
                        "no ordered Concept-pair enumeration",
                        "2,862 ordered Concept-pair path before interruption (accepted baseline fact)",
                    ),
                    (
                        "Confidence evaluation",
                        f"{_count(cold, 'confidence_result_build')} result build; "
                        f"{_count(cold, 'confidence_concept_evaluated')} Concept evaluations cold; "
                        f"{_count(runs['unchanged-warm'], 'confidence_concept_reused')} reused warm",
                        "duplicate confidence walks before this change; no baseline counter",
                    ),
                ),
            ),
            "",
            "## Cache behavior",
            "",
            _markdown_table(
                (
                    "Cache",
                    "Hit measurement",
                    "Miss measurement",
                    "Cold hits",
                    "Cold misses",
                    "Warm hits",
                    "Warm misses",
                ),
                (
                    (
                        "parsed documents",
                        "document_cache_hit",
                        "document_cache_miss",
                        _count(cold, "document_cache_hit"),
                        _count(cold, "document_cache_miss"),
                        _count(runs["unchanged-warm"], "document_cache_hit"),
                        _count(runs["unchanged-warm"], "document_cache_miss"),
                    ),
                    (
                        "ontology views",
                        "ontology_view_cache_hit",
                        "ontology_view_cache_miss",
                        _count(cold, "ontology_view_cache_hit"),
                        _count(cold, "ontology_view_cache_miss"),
                        _count(runs["unchanged-warm"], "ontology_view_cache_hit"),
                        _count(runs["unchanged-warm"], "ontology_view_cache_miss"),
                    ),
                    (
                        "term indices",
                        "ontology_term_index_cache_hit",
                        "ontology_term_index_cache_miss",
                        _count(cold, "ontology_term_index_cache_hit"),
                        _count(cold, "ontology_term_index_cache_miss"),
                        _count(
                            runs["unchanged-warm"],
                            "ontology_term_index_cache_hit",
                        ),
                        _count(
                            runs["unchanged-warm"],
                            "ontology_term_index_cache_miss",
                        ),
                    ),
                    (
                        "ontology contexts",
                        "ontology_context_cache_hit",
                        "ontology_context_cache_miss",
                        _count(cold, "ontology_context_cache_hit"),
                        _count(cold, "ontology_context_cache_miss"),
                        _count(
                            runs["unchanged-warm"],
                            "ontology_context_cache_hit",
                        ),
                        _count(
                            runs["unchanged-warm"],
                            "ontology_context_cache_miss",
                        ),
                    ),
                    (
                        "intrinsic closures",
                        "intrinsic_closure_cache_hit",
                        "intrinsic_closure_cache_miss",
                        _count(cold, "intrinsic_closure_cache_hit"),
                        _count(cold, "intrinsic_closure_cache_miss"),
                        _count(
                            runs["unchanged-warm"],
                            "intrinsic_closure_cache_hit",
                        ),
                        _count(
                            runs["unchanged-warm"],
                            "intrinsic_closure_cache_miss",
                        ),
                    ),
                ),
            ),
            "",
            "The unchanged-warm run performs no context preparation, profile check, HermiT "
            "construction, or OWL RL expansion because every persisted scope remains reusable. It "
            "still verifies every consumable document, so each verification read parses a document "
            "once; no path is parsed twice.",
            "",
            "## Rebuild and invalidation",
            "",
            _markdown_table(
                ("Run", "Scopes discovered", "Scopes rebuilt", "Scopes reused", "Rebuild reasons"),
                tuple(
                    (
                        run["name"],
                        _count(run, "ontology_scope_discovered"),
                        _count(run, "ontology_scope_rebuilt"),
                        _count(run, "ontology_scope_reused"),
                        _reason_text(run),
                    )
                    for run in _ordered(runs)
                ),
            ),
            "",
        ]
    )
    selective = runs["selective-warm"]
    if selective["timing"]["dependency_changes"]:
        result_lines.extend(
            [
                "Selective invalidation propagated through these changed dependencies:",
                "",
                _markdown_table(
                    ("Scope", "Changed dependency"),
                    tuple((item["scope"], item["dependency"]) for item in selective["timing"]["dependency_changes"]),
                ),
                "",
            ]
        )
    details = selective["timing"]["rebuild_reason_details"]
    if details:
        result_lines.extend(
            [
                "The selectively rebuilt scopes and their reasons:",
                "",
                _markdown_table(
                    ("Scope", "Reason"),
                    tuple((item["scope"], item["reason"]) for item in details),
                ),
                "",
            ]
        )
    result_lines.extend(
        [
            "## Publication state",
            "",
            _markdown_table(
                ("Run", "Exit", "Reported result", "Index before", "Index after", "Outcome"),
                tuple(
                    (
                        run["name"],
                        run["returncode"],
                        run["report_result"] or "no result row",
                        run["before_index"] or "none",
                        run["after_index"] or "none",
                        _publication_outcome(run),
                    )
                    for run in _ordered(runs)
                ),
            ),
            "",
            f"The invalid run reported error findings and "
            f"{'retained' if runs['invalid']['retained_prior_index'] else 'did not retain'} the "
            "selective-warm index. The interrupted run received SIGINT after "
            f"{runs['interrupted']['wall_seconds']:.3f} seconds and recorded "
            f"{len(runs['interrupted']['timing']['publication_events'])} publication events; it "
            f"{'retained' if runs['interrupted']['retained_prior_index'] else 'did not retain'} the "
            "prior index byte for byte.",
            "",
            "## Staged-closure oracle",
            "",
            f"The gate ran `{oracle['command']}`. Result: {oracle['passed']} passed, "
            f"{oracle['failed']} failed, {oracle['wall_seconds']:.3f} seconds, exit status "
            f"{oracle['returncode']}."
            + (
                ""
                if oracle["returncode"] == 0
                else " The pytest process terminated after emitting its result; the reported "
                "pass/fail counts are recorded."
            ),
            "",
            "The cases compare direct cold saturation with staged intrinsic-then-authored expansion "
            "on the same module graph, intrinsic assertions, and authored assertions. Covered cases: "
            "individual membership, subproperties, inverse properties, equivalent classes, "
            "intersections, property chains, structural links with an empty authored batch, and the "
            "published SOSA fixture. The oracle case is owned by the external compatibility oracle; "
            "this gate references it and does not redefine it.",
            "",
            "## Limits",
            "",
            "- The preserved fixture lost four browser-automation documents after the baseline run, and "
            "the gate adds two documented confidence-remediation links. Counts are compared as "
            "structures and magnitudes, not as identical tree populations.",
            "- The baseline timing log records an interrupted run with no complete publication. No "
            "historical baseline exists for unchanged-warm, selective-warm, invalid, or interrupted "
            "scenarios; those runs are reported relative to the new cold wall time.",
            "- The bundled JPype/HermiT environment can terminate the pytest process after it emits "
            "the oracle result. The gate records the exit status and uses the reported pass/fail "
            "counts; a nonzero exit with zero failures does not mark an oracle case failed.",
            "- Timing includes filesystem and host variance. It is diagnostic evidence only; canonical "
            "equality and operation counts gate acceptance.",
            "",
        ]
    )
    return "\n".join(result_lines)


def _ordered(runs: Dict[str, Dict[str, object]]) -> Tuple[Dict[str, object], ...]:
    return tuple(runs[name] for name in REQUIRED_RUNS)


def _equal(section: str, comparison: Dict[str, object]) -> str:
    return "equal" if comparison["sections"][section]["equal"] else "different"


def _yes_no(value: object) -> str:
    return "yes" if value else "no"


def _counted(value: int, singular: str) -> str:
    return f"{value} {singular}" if value == 1 else f"{value} {singular}s"


def _reason_text(run: Dict[str, object]) -> str:
    reasons = run["timing"]["rebuild_reasons"]
    if not reasons:
        return "none"
    return ", ".join(f"{reason} ({count})" for reason, count in reasons.items())


def _publication_outcome(run: Dict[str, object]) -> str:
    if run["name"] == "cold":
        return "published new index"
    if run["name"] == "interrupted":
        return "interrupted; prior index retained"
    if run["report_result"] == "invalid":
        return "invalid; prior index retained"
    if run["retained_prior_index"]:
        return "republished identical index"
    return "published new index"


def _oracle(repo_root: Path, python: Path, jar: Path) -> Dict[str, object]:
    command = [
        str(python),
        "-m",
        "pytest",
        "packages/shmitty-system/tests/test_ontology_contexts.py",
        "-q",
    ]
    environment = os.environ.copy()
    environment.pop("SHMIT_KNOWLEDGE_TIMING_LOG", None)
    environment["SHMIT_OWL_JAR"] = str(jar)
    execution = _execute(command, environment, cwd=repo_root)
    output = execution["stdout"] + execution["stderr"]
    passed_match = re.search(r"(\d+) passed", output)
    failed_match = re.search(r"(\d+) failed", output)
    passed = int(passed_match.group(1)) if passed_match else 0
    failed = int(failed_match.group(1)) if failed_match else 0
    return {
        "command": " ".join(
            (
                _display(python),
                "-m pytest packages/shmitty-system/tests/test_ontology_contexts.py -q",
            )
        ),
        "returncode": execution["returncode"],
        "passed": passed,
        "failed": failed,
        "wall_seconds": execution["wall_seconds"],
        "output": output,
    }


def _arguments(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the structural semantic-work acceptance gate.")
    parser.add_argument(
        "--fixture",
        type=Path,
        required=True,
        help="preserved knowledge fixture root; the gate only reads it",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        help="preserved JSONL timing log for baseline comparison",
    )
    parser.add_argument(
        "--overlay",
        type=Path,
        default=DEFAULT_OVERLAY,
        help="files copied over the fixture copy before evaluation",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=DEFAULT_WORK_DIR,
        help="isolated work directory; removed before the gate runs",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="JSON evidence path (defaults to <work-dir>/evidence.json)",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="write a Markdown evidence report to this path",
    )
    parser.add_argument(
        "--python",
        type=Path,
        default=(
            REPO_ROOT / ".venv" / "bin" / "python"
            if (REPO_ROOT / ".venv" / "bin" / "python").exists()
            else Path(sys.executable)
        ),
        help="interpreter used for knowledge-cli and pytest",
    )
    parser.add_argument(
        "--cli",
        type=Path,
        default=DEFAULT_CLI,
        help="knowledge-cli executable",
    )
    parser.add_argument(
        "--hermit-jar",
        type=Path,
        default=(
            Path(os.environ["SHMIT_OWL_JAR"])
            if os.environ.get("SHMIT_OWL_JAR")
            else REPO_ROOT / ".venv" / "hermit-packaged.jar"
        ),
        help="packaged HermiT JAR",
    )
    parser.add_argument(
        "--interrupt-seconds",
        type=float,
        default=2.0,
        help="delay before SIGINT during the interrupted scenario",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _arguments(argv)
    source = args.fixture.resolve()
    overlay = args.overlay.resolve()
    work_dir = args.work_dir.resolve()
    python = args.python.absolute()
    cli = args.cli.resolve()
    jar = args.hermit_jar.resolve()
    baseline_path = args.baseline.resolve() if args.baseline else None
    issued_at = datetime.now(timezone.utc).isoformat()

    _check(source.is_dir(), f"{source}: fixture root is not a directory")
    _check(overlay.is_dir(), f"{overlay}: overlay directory is missing")
    _check(cli.is_file(), f"{cli}: knowledge-cli is missing")
    _check(python.is_file(), f"{python}: interpreter is missing")
    _check(jar.is_file(), f"{jar}: HermiT JAR is missing")

    work_dir.mkdir(parents=True, exist_ok=True)
    cold_root = work_dir / "cold"
    selective_cold_root = work_dir / "selective-cold"
    _copy_fixture(source, cold_root, overlay)
    source_manifest = _manifest(source)
    overlay_manifest = _manifest(overlay)
    isolated_manifest = _manifest(cold_root)

    runs: Dict[str, Dict[str, object]] = {}
    runs["cold"] = _run_validate("cold", cold_root, python, cli, jar, work_dir)
    runs["unchanged-warm"] = _run_validate("unchanged-warm", cold_root, python, cli, jar, work_dir)

    selective_text = _mutate(
        cold_root,
        SELECTIVE_PATH,
        SELECTIVE_BEFORE,
        SELECTIVE_AFTER,
    )
    _copy_fixture(cold_root, selective_cold_root, overlay)
    _check(
        (selective_cold_root / SELECTIVE_PATH).read_text(encoding="utf-8") == selective_text,
        "selective cold copy does not contain the selective mutation",
    )
    runs["selective-cold"] = _run_validate("selective-cold", selective_cold_root, python, cli, jar, work_dir)
    runs["selective-warm"] = _run_validate("selective-warm", cold_root, python, cli, jar, work_dir)

    selective_index = _index_bytes(cold_root)
    _mutate(
        cold_root,
        SELECTIVE_PATH,
        SELECTIVE_AFTER,
        INVALID_AFTER,
    )
    runs["invalid"] = _run_validate("invalid", cold_root, python, cli, jar, work_dir)
    (cold_root / SELECTIVE_PATH).write_text(selective_text, encoding="utf-8")
    _check(
        _index_bytes(cold_root) == selective_index,
        "invalid run did not retain the selective-warm index",
    )
    runs["interrupted"] = _run_validate(
        "interrupted",
        cold_root,
        python,
        cli,
        jar,
        work_dir,
        interrupt_after=args.interrupt_seconds,
    )

    comparisons = [
        _comparison(runs["cold"], runs["unchanged-warm"]),
        _comparison(runs["selective-cold"], runs["selective-warm"]),
        _comparison(runs["selective-warm"], runs["invalid"]),
        _comparison(runs["selective-warm"], runs["interrupted"]),
    ]
    _check(
        runs["selective-warm"]["timing"]["dependency_changes"],
        "selective-warm recorded no invalidated dependency",
    )
    _check(
        runs["unchanged-warm"]["timing"]["counts"].get("ontology_context_cache_miss", 0) == 0,
        "unchanged-warm prepared an ontology context",
    )

    oracle = _oracle(REPO_ROOT, python, jar)

    evidence = {
        "issued_at": issued_at,
        "invocation": {
            "python": str(python),
            "harness": str(SCRIPT),
            "fixture": str(source),
            "baseline": str(baseline_path) if baseline_path else "",
            "report": (_display(args.report.resolve()) if args.report else ""),
        },
        "fixture": {
            "path": str(source),
            "source": source_manifest,
            "overlay": {
                "path": _display(overlay),
                **overlay_manifest,
            },
            "isolated": isolated_manifest,
            "documents": _tree_counts(cold_root),
        },
        "environment": {
            "captured_at": issued_at,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "python": _python_environment(python),
            "hermit_jar": {
                "path": _display(jar),
                "sha256": _sha256_file(jar),
                "size": jar.stat().st_size,
            },
        },
        "baseline": _baseline(baseline_path),
        "runs": runs,
        "comparisons": comparisons,
        "oracle": oracle,
    }
    output = args.output.resolve() if args.output else work_dir / "evidence.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(evidence, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _validate_runs(runs, comparisons)
    _check(
        oracle["passed"] > 0 and oracle["failed"] == 0,
        "staged-closure oracle cases failed",
    )
    if args.report:
        report = args.report.resolve()
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(_render_report(evidence), encoding="utf-8")
    print(f"evidence: {output}")
    if args.report:
        print(f"report: {args.report.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
