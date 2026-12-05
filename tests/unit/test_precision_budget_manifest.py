"""Precision and budget lock manifest (#1088).

The manifest is the list of numeric precision locks and budget locks, including
the corpus baseline and the 20 s corpus budget. Capability locks are not in it.

``sha256sum -c docs/locks/precision_budget_manifest.sha256`` from the repo root
checks the pin. This test is what the ``test`` CI job runs. A change to the
manifest bytes fails the pin. A change to a cited source fails the source check
even if the pin was left alone.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from openmatlab.qa.corpus.pipeline import DEFAULT_CORPUS_TIMEOUT, ENTRY_TIMEOUT_FLOOR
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
