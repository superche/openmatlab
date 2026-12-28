"""Statement calls to a user lsim must not be captured by the builtin (M22 Cut 2)."""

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


def test_nested_lsim_statement_runs_user_function(tmp_path):
    (tmp_path / "outer_lsim.m").write_text(
        "function y = outer_lsim()\n"
        "  y = 0;\n"
        "  lsim();\n"
        "  y = y + 100;\n"
        "  function lsim()\n"
        "    y = 1;\n"
        "  end\n"
        "end\n",
        encoding="utf-8",
    )
    s = _session(tmp_path)
    ReplSession(s).run_line("r = outer_lsim();")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 101.0


def test_local_lsim_statement_runs_user_function(tmp_path):
    (tmp_path / "local_lsim.m").write_text(
        "function r = local_lsim()\n"
        "  lsim();\n"
        "  r = 7;\n"
        "end\n"
        "function lsim()\n"
        "end\n",
        encoding="utf-8",
    )
    s = _session(tmp_path)
    ReplSession(s).run_line("r = local_lsim();")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 7.0


def test_private_lsim_statement_runs_user_function(tmp_path):
    priv = tmp_path / "private"
    priv.mkdir()
    (priv / "lsim.m").write_text("function lsim()\nend\n", encoding="utf-8")
    (tmp_path / "priv_lsim.m").write_text(
        "function r = priv_lsim()\n"
        "  lsim();\n"
        "  r = 3;\n"
        "end\n",
        encoding="utf-8",
    )
    s = _session(tmp_path)
    ReplSession(s).run_line("r = priv_lsim();")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 3.0


def test_builtin_lsim_statement_still_skips_ans():
    pytest.importorskip("matplotlib")
    s = Session.create_default()
    ReplSession(s).run_line("t = linspace(0, 1, 11); lsim(tf(1, [1 1]), t, t);")
    with pytest.raises(KeyError):
        s.workspace.get("ans")


def test_workspace_variable_lsim_stays_a_variable():
    s = Session.create_default()
    ReplSession(s).run_line("lsim = 9; r = lsim;")
    assert float(s.workspace.get("r").backend_buffer().reshape(-1)[0]) == 9.0
