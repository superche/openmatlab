"""Precision and budget lock manifest (#1088).

The manifest is the list of numeric precision locks and budget locks, including
the corpus baseline and the 20 s corpus budget. Capability locks are not in it.

``sha256sum -c docs/locks/precision_budget_manifest.sha256`` from the repo root
checks the pin. This test is what the ``test`` CI job runs. A change to the
manifest bytes fails the pin. A change to a cited source fails the source check
even if the pin was left alone.

The same pin also records corpus worker concurrency, the whole
``ENTRY_TIMEOUT_FLOOR`` table, the nightly workflow bytes, and a per-file
SHA-256 of the tests that hold the gate, runner, and pipeline timeout and
classification assertions and the scalar numeric assertions of the evaluator
and NumPy backend. A per-file digest fails if any byte changes, including an
assertion rewrite that keeps a substring.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from openmatlab.qa.corpus.pipeline import (
    DEFAULT_CORPUS_TIMEOUT,
    ENTRY_TIMEOUT_FLOOR,
    _FORMULA,
)
from openmatlab.qa.corpus.runner import DEFAULT_TIMEOUT as RUNNER_DEFAULT_TIMEOUT

pytestmark = [pytest.mark.unit]

_ROOT = Path(__file__).resolve().parents[2]
_MANIFEST = _ROOT / "docs/locks/precision_budget_manifest.json"
_PIN = _ROOT / "docs/locks/precision_budget_manifest.sha256"
_MARKER = "matlab2tikz/ACID/005_markerSizes2"


def _load():
    raw = _MANIFEST.read_bytes()
    return raw, json.loads(raw)


def test_manifest_hash_matches_pin():
    raw, _doc = _load()
    digest, rel = _PIN.read_text().split()
    assert rel == "docs/locks/precision_budget_manifest.json"
    assert hashlib.sha256(raw).hexdigest() == digest


def test_manifest_separates_precision_and_budget_from_capability_locks():
    _raw, doc = _load()
    assert set(doc) >= {"precision", "budget"}
    assert "capability" not in doc
    assert doc["precision"] and doc["budget"]
    assert {row["kind"] for row in doc["precision"]} == {"precision"}
    assert {row["kind"] for row in doc["budget"]} == {"budget"}
    ids = [row["id"] for row in doc["precision"]]
    assert "ode_default_atol" in ids and "ode_tight_atol" in ids


def test_precision_fragments_and_event_wiring_are_unchanged():
    _raw, doc = _load()
    ode = (_ROOT / "tests/unit/test_ode_quad_opt.py").read_text()
    assert "PRECISION locks" in ode and "CAPABILITY locks" in ode
    assert '_precision_lock("ode_default_atol")' in ode
    assert '_precision_lock("ode_tight_atol")' in ode
    for row in doc["precision"]:
        text = (_ROOT / row["file"]).read_text()
        for fragment in row["fragments"]:
            assert fragment in text, (row["id"], fragment)
        feature = row.get("feature_token_file")
        if feature:
            assert f"<= {row['token']}" in (_ROOT / feature).read_text()


def test_budget_locks_match_the_corpus_sources():
    _raw, doc = _load()
    by_id = {row["id"]: row["value"] for row in doc["budget"]}
    assert by_id["corpus_default_timeout_s"] == DEFAULT_CORPUS_TIMEOUT == 20.0
    assert by_id["corpus_marker_sizes_floor_s"] == ENTRY_TIMEOUT_FLOOR[_MARKER] == 60.0
    assert by_id["corpus_runner_default_timeout_s"] == RUNNER_DEFAULT_TIMEOUT == 30.0
    baseline = _ROOT / "docs/corpus/results.json"
    assert hashlib.sha256(baseline.read_bytes()).hexdigest() == by_id["corpus_baseline_sha256"]
    meta = json.loads(baseline.read_text())
    assert meta["timeout"] == by_id["corpus_baseline_timeout_s"] == 20.0
    assert meta["commit"] == by_id["corpus_baseline_commit"]


def _budget():
    _raw, doc = _load()
    return {row["id"]: row["value"] for row in doc["budget"]}


def _assignments(tree: ast.AST, name: str) -> list[ast.Assign]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            found.append(node)
    return found


# Per-file SHA-256. These files hold the timeout and classification assertions
# of the corpus gate, runner, and pipeline, the numeric assertions of the
# evaluator and NumPy backend scalar paths, and this module (so the checks
# below stay pinned). Order is the manifest key order.
_ASSERTION_FILES = (
    "features/corpus_classifier.feature",
    "features/corpus_report.feature",
    "features/corpus_runner.feature",
    "tests/bdd/test_corpus_classifier_bdd.py",
    "tests/bdd/test_corpus_report_bdd.py",
    "tests/bdd/test_corpus_runner_bdd.py",
    "tests/unit/test_corpus_entry_timeout.py",
    "tests/unit/test_corpus_observation.py",
    "tests/unit/test_corpus_preprocess_classify.py",
    "tests/unit/test_corpus_report_triage.py",
    "tests/unit/test_corpus_runner.py",
    "tests/unit/test_corpus_runner_cpu_budget.py",
    "features/array_numpy.feature",
    "features/evaluator.feature",
    "tests/bdd/test_array_numpy_bdd.py",
    "tests/bdd/test_evaluator_bdd.py",
    "tests/unit/test_evaluator.py",
    "tests/unit/test_numpy_backend.py",
    "tests/unit/test_precision_budget_manifest.py",
)

_FLOOR = {"matlab2tikz/ACID/005_markerSizes2": 60.0}
_WORKERS = "jobs or max(1, os.cpu_count() or 2)"
_RUN_COMMAND = 'python -m openmatlab.qa.corpus run --sample "$S" --out /tmp/corpus-results.json'
_SAMPLE_LINE = 'if [ "${{ github.event_name }}" = "pull_request" ]; then S=10; else S=0; fi'
_REPORT_COMMAND = (
    "python -m openmatlab.qa.corpus report --results /tmp/corpus-results.json "
    "--baseline docs/corpus/results.json --out /tmp/REPORT.md"
)
_GATE_COMMAND = "python -m openmatlab.qa.corpus gate /tmp/corpus-results.json"
_CRON_LINE = '- cron: "17 18 * * *"'
_TIMEOUT_ARG = "rp.add_argument('--timeout', type=float, default=DEFAULT_CORPUS_TIMEOUT)"
_POOL = (
    "with ThreadPoolExecutor(max_workers=effective_workers) as ex:\n"
    "    return [r for rs in ex.map(one, js) for r in rs]"
)
_TIMEOUT_FOR = (
    "def timeout_for(entry_id: str, timeout: float) -> float:\n"
    '    """Wall-clock budget for one entry. Floors apply only at the default timeout."""\n'
    "    if timeout != DEFAULT_CORPUS_TIMEOUT:\n"
    "        return timeout\n"
    "    return ENTRY_TIMEOUT_FLOOR.get(entry_id, timeout)"
)


def test_cli_timeout_default_pool_and_floor_shapes():
    values = _budget()
    main = ast.parse((_ROOT / "src/openmatlab/qa/corpus/__main__.py").read_text(encoding="utf-8"))
    timeout_args = []
    for node in ast.walk(main):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "add_argument":
            continue
        if node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "--timeout":
            timeout_args.append(node)
    assert len(timeout_args) == 1
    assert ast.unparse(timeout_args[0]) == values["corpus_cli_timeout_default"] == _TIMEOUT_ARG
    defaults = [kw.value for kw in timeout_args[0].keywords if kw.arg == "default"]
    assert len(defaults) == 1 and isinstance(defaults[0], ast.Name) and defaults[0].id == "DEFAULT_CORPUS_TIMEOUT"
    assert DEFAULT_CORPUS_TIMEOUT == 20.0
    workflow = (_ROOT / ".github/workflows/corpus.yml").read_text(encoding="utf-8")
    assert values["corpus_workflow_timeout_flag_count"] == 0
    assert workflow.count("--timeout") == 0
    assert "--timeout" not in values["corpus_workflow_run_command"]

    pipeline = ast.parse((_ROOT / "src/openmatlab/qa/corpus/pipeline.py").read_text(encoding="utf-8"))
    pools = []
    for node in ast.walk(pipeline):
        if not isinstance(node, ast.With) or len(node.items) != 1:
            continue
        ctx = node.items[0].context_expr
        if isinstance(ctx, ast.Call) and isinstance(ctx.func, ast.Name) and ctx.func.id == "ThreadPoolExecutor":
            pools.append(node)
    assert len(pools) == 1
    assert ast.unparse(pools[0]) == values["corpus_effective_workers_pool"] == _POOL
    workers_kw = [kw.value for kw in pools[0].items[0].context_expr.keywords if kw.arg == "max_workers"]
    assert len(workers_kw) == 1 and isinstance(workers_kw[0], ast.Name) and workers_kw[0].id == "effective_workers"

    floors = [node for node in pipeline.body if isinstance(node, ast.FunctionDef) and node.name == "timeout_for"]
    assert len(floors) == 1
    assert ast.unparse(floors[0]) == values["corpus_timeout_for_shape"] == _TIMEOUT_FOR


def test_entry_timeout_floor_table_is_the_whole_mapping():
    table = _budget()["corpus_entry_timeout_floor_table"]
    assert table == _FLOOR == dict(ENTRY_TIMEOUT_FLOOR)
    assert set(ENTRY_TIMEOUT_FLOOR) == set(_FLOOR)


def test_effective_concurrency_matches_cli_formula_and_workflow():
    values = _budget()
    assert values["corpus_cli_jobs_default"] is None
    main = ast.parse((_ROOT / "src/openmatlab/qa/corpus/__main__.py").read_text(encoding="utf-8"))
    jobs_args = []
    for node in ast.walk(main):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "add_argument":
            continue
        if node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "--jobs":
            jobs_args.append(node)
    assert len(jobs_args) == 1
    defaults = [kw.value for kw in jobs_args[0].keywords if kw.arg == "default"]
    assert len(defaults) == 1 and isinstance(defaults[0], ast.Constant) and defaults[0].value is None
    kwargs = _assignments(main, "kwargs")
    assert len(kwargs) == 1
    assert ast.unparse(kwargs[0]) == "kwargs = {'ids': ids, 'timeout': a.timeout, 'jobs': a.jobs}"

    assert values["corpus_effective_workers_formula"] == _FORMULA == _WORKERS
    pipeline = ast.parse((_ROOT / "src/openmatlab/qa/corpus/pipeline.py").read_text(encoding="utf-8"))
    formulas = _assignments(pipeline, "_FORMULA")
    workers = _assignments(pipeline, "effective_workers")
    cpu_fns = [
        node for node in ast.walk(pipeline)
        if isinstance(node, ast.FunctionDef) and node.name == "_cpu_count"
    ]
    assert len(formulas) == 1 and isinstance(formulas[0].value, ast.Constant) and formulas[0].value.value == _WORKERS
    assert len(workers) == 1
    assert ast.unparse(workers[0]) == "effective_workers = jobs or max(1, _cpu_count() or 2)"
    assert len(cpu_fns) == 1
    assert ast.unparse(cpu_fns[0]) == (
        "def _cpu_count():\n"
        "    count = os.cpu_count()\n"
        "    cpu_seen.append(count)\n"
        "    return count"
    )

    workflow = (_ROOT / ".github/workflows/corpus.yml").read_text(encoding="utf-8")
    assert values["corpus_workflow_run_command"] == _RUN_COMMAND
    assert "--jobs" not in _RUN_COMMAND
    assert workflow.count(_RUN_COMMAND) == 1
    assert workflow.count("--jobs") == 0


def test_nightly_workflow_parameters_match_the_lock():
    raw = (_ROOT / ".github/workflows/corpus.yml").read_bytes()
    text = raw.decode()
    values = _budget()
    assert hashlib.sha256(raw).hexdigest() == values["corpus_workflow_sha256"]
    assert values["corpus_nightly_timeout_minutes"] == 45
    assert text.count("timeout-minutes: 45") == 1
    assert values["corpus_nightly_schedule_cron"] == "17 18 * * *"
    assert text.count(_CRON_LINE) == 1
    assert values["corpus_nightly_non_pr_sample"] == 0
    assert text.count(_SAMPLE_LINE) == 1
    assert values["corpus_workflow_report_baseline"] == "docs/corpus/results.json"
    assert text.count(_REPORT_COMMAND) == 1
    assert values["corpus_workflow_gate_command"] == _GATE_COMMAND
    assert "--baseline" not in _GATE_COMMAND and "--jobs" not in _GATE_COMMAND
    assert text.count(_GATE_COMMAND) == 1
    results_tree = ast.parse((_ROOT / "src/openmatlab/qa/corpus/results.py").read_text(encoding="utf-8"))
    path_fns = [node for node in results_tree.body if isinstance(node, ast.FunctionDef) and node.name == "path"]
    assert len(path_fns) == 1
    assert ast.unparse(path_fns[0]) == (
        "def path() -> Path:\n"
        "    return repo_root() / 'docs' / 'corpus' / 'results.json'"
    )
    cli = ast.parse((_ROOT / "src/openmatlab/qa/corpus/__main__.py").read_text(encoding="utf-8"))
    gate_flags = [
        node for node in ast.walk(cli)
        if isinstance(node, ast.Call) and ast.unparse(node) == (
            "gg.add_argument('--baseline', default=None, "
            "help='baseline results JSON (default docs/corpus/results.json)')"
        )
    ]
    assert len(gate_flags) == 1
    loads = [
        node for node in ast.walk(cli)
        if isinstance(node, ast.Assign) and ast.unparse(node) == (
            "base = results.load(Path(a.baseline) if a.baseline else None).get('records', [])"
        )
    ]
    assert len(loads) == 1
    counts = values["corpus_workflow_fragment_counts"]
    assert counts == {
        "timeout-minutes: 45": 1,
        _CRON_LINE: 1,
        _SAMPLE_LINE: 1,
        _RUN_COMMAND: 1,
        _REPORT_COMMAND: 1,
        _GATE_COMMAND: 1,
        "--jobs": 0,
    }
    for fragment, count in counts.items():
        assert text.count(fragment) == count


def test_assertion_files_match_registered_sha256():
    registered = _budget()["locked_assertion_files_sha256"]
    assert list(registered) == list(_ASSERTION_FILES)
    for rel in _ASSERTION_FILES:
        digest = hashlib.sha256((_ROOT / rel).read_bytes()).hexdigest()
        assert digest == registered[rel], rel


def test_no_docs_corpus_results_json_baseline_file():
    assert _budget()["docs_corpus_results_json_baseline"] is None
    assert list(_ROOT.rglob("docs-corpus-results.json")) == []
    for path in (_ROOT / ".github").rglob("*"):
        if path.is_file() and path.suffix in {".yml", ".yaml"}:
            assert "docs-corpus-results.json" not in path.read_text(encoding="utf-8")
