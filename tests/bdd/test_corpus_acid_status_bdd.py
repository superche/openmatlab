"""ACID status is read through the actual sandboxed corpus driver."""
from pathlib import Path

import pytest
from pytest_bdd import parsers, scenarios, then, when

from openmatlab.qa.corpus.manifest import Entry, Manifest
from openmatlab.qa.corpus.pipeline import run_corpus
from openmatlab.qa.corpus.report import rate_of, regressions, render
from openmatlab.qa.corpus.runner import run_one

pytestmark = [pytest.mark.unit, pytest.mark.bdd, pytest.mark.needs_numpy]
scenarios("../../features/corpus_acid_status.feature")


@pytest.fixture
def ctx():
    return {}


@when(parsers.parse("the sandboxed ACID scene returns {case}"))
def acid_scene(ctx, case, tmp_path, monkeypatch):
    ctx["case"] = case
    body = {
        "skip": "stat.skip = true;",
        "ordinary": "stat.description = 'fixture'; disp('Skipping');",
        "false": "stat.skip = false;",
        "runtime error": "stat.skip = true; error('fixture:boom', 'boom');",
        "malformed": "stat.skip = [true false];",
        "missing": "stat.description = 'fixture';",
        "exit": "exit(0);",
    }[case]
    rel = Path("matlab2tikz/pin/test/scene.m")
    src = tmp_path / rel
    src.parent.mkdir(parents=True)
    src.write_text(f"function stat = scene()\n{body}\nend\n", encoding="utf-8")
    call = "scene();" if case == "missing" else "status = scene();"
    e = Entry("acid-fixture", "matlab2tikz", "fixture", "", "pin", "", "MIT",
              "acid-scene", rel.as_posix(), call)
    monkeypatch.setenv("OPENMATLAB_CORPUS_CACHE", str(tmp_path))
    ctx["rec"], = run_corpus(Manifest({}, {}, [e]), jobs=1, timeout=20)


@then(parsers.parse("its T0 parse passes and T1 and T2 are {verdict}"))
def tiers(ctx, verdict):
    rec = ctx["rec"]
    assert rec["t0"] == "pass"
    assert rec["t1"] == rec["t2"] == rec["status"] == verdict, rec
    if verdict == "skip":
        assert rec["category"] == "upstream-skip"
        assert rec["message"] == "ACID returned status.skip=true"
        assert "`upstream-skip`" in render([rec])
        assert rate_of([rec], "T1") == rate_of([rec], "T2") == (0, 1)
    elif ctx["case"] == "exit":
        # Current runtime rejects exit as undefined; if implemented, an early
        # successful process exit is still not a returned ACID verdict.
        assert (rec["error_id"] == "OpenMATLAB:corpus:InvalidACIDStatus"
                or rec["message"] == "Undefined function or variable: exit"), rec
    elif verdict == "error":
        expected_id = "fixture:boom" if ctx["case"] == "runtime error" else "OpenMATLAB:corpus:InvalidACIDStatus"
        assert rec["error_id"] == expected_id, rec


@then("only a genuine pass satisfies a formerly passing baseline")
def baseline_gate(ctx):
    rec = ctx["rec"]
    expected = [] if rec["status"] == "pass" else ["acid-fixture"]
    assert regressions([rec], [{"id": "acid-fixture", "status": "pass"}]) == expected


@when("an ordinary script assigns a skip field")
def ordinary(ctx, tmp_path):
    src = tmp_path / "ordinary.m"
    src.write_text("status.skip=true; disp('Skipping');\n", encoding="utf-8")
    ctx["ordinary"] = run_one(src, timeout=20)


@then("the ordinary script still passes")
def ordinary_pass(ctx):
    assert ctx["ordinary"].status == "pass"
