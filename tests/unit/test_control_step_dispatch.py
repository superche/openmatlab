"""Statement calls to a user step must not be captured by the builtin (M22 Cut 1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from openmatlab.host.repl import ReplSession
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]


def _session(tmp_path: Path) -> Session:
    s = Session.create_default()
    s.path.addpath(tmp_path)
    return s


def test_nested_step_statement_runs_user_function(tmp_path):
    (tmp_path / "outer_step.m").write_text(
        "function y = outer_step()\n"
        "  y = 0;\n"
        "  step();\n"
        "  y = y + 100;\n"
        "  function step()\n"
        "    y = 1;\n"
        "  end\n"
        "end\n",
        encoding="utf-8",
    )
    s = _session(tmp_path)
    ReplSession(s).run_line("r = outer_step();")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 101.0


def test_local_step_statement_runs_user_function(tmp_path):
    (tmp_path / "local_step.m").write_text(
        "function r = local_step()\n"
        "  step();\n"
        "  r = 7;\n"
        "end\n"
        "function step()\n"
        "end\n",
        encoding="utf-8",
    )
    s = _session(tmp_path)
    ReplSession(s).run_line("r = local_step();")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 7.0


def test_private_step_statement_runs_user_function(tmp_path):
    priv = tmp_path / "private"
    priv.mkdir()
    (priv / "step.m").write_text("function step()\nend\n", encoding="utf-8")
    (tmp_path / "priv_step.m").write_text(
        "function r = priv_step()\n"
        "  step();\n"
        "  r = 3;\n"
        "end\n",
        encoding="utf-8",
    )
    s = _session(tmp_path)
    ReplSession(s).run_line("r = priv_step();")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 3.0


def test_builtin_step_statement_still_skips_ans():
    pytest.importorskip("matplotlib")
    s = Session.create_default()
    ReplSession(s).run_line("step(tf(1, [1 1]));")
    with pytest.raises(KeyError):
        s.workspace.get("ans")
