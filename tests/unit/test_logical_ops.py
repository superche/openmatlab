"""Logical operators ~ & | && || and not/and/or/xor (Issue #413)."""

from __future__ import annotations

import numpy as np
import pytest

from openmatlab.host.repl import ReplSession
from openmatlab.lang.ast_nodes import BinOp, UnaryOp
from openmatlab.lang.parser import parse
from openmatlab.runtime.evaluator import EvalError
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]


def _x(expr: str):
    s = Session.create_default()
    ReplSession(s).run_line(f"x = {expr};")
    v = np.asarray(s.workspace.get("x").backend_buffer())
    return v.dtype, v.reshape(-1, order="F").tolist()


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("~true", [False]),
        ("~[1 0 2]", [False, True, False]),
        ("[1 0 1] & [1 1 0]", [True, False, False]),
        ("[1 0 1] | [0 0 1]", [True, False, True]),
        ("1 && 0", [False]),
        ("0 || 2", [True]),
        ("not([1 0])", [False, True]),
        ("and(1, [0 1])", [False, True]),
        ("or(0, 0)", [False]),
        ("xor([1 1], [0 1])", [True, False]),
    ],
)
def test_results_are_logical(expr, expected):
    dtype, vals = _x(expr)
    assert dtype == np.bool_
    assert vals == expected


def test_precedence_matches_matlab():
    # || < && < | < & < relational < ... < unary ~ (above +, below ^)
    (stmt,) = parse("a || b && c")
    assert stmt.expr.op == "||" and stmt.expr.right.op == "&&"
    (stmt,) = parse("a | b & c")
    assert stmt.expr.op == "|" and stmt.expr.right.op == "&"
    (stmt,) = parse("a < b & c > d")
    assert stmt.expr.op == "&"
    (stmt,) = parse("~a + 1")
    assert isinstance(stmt.expr, BinOp) and isinstance(stmt.expr.left, UnaryOp)
    assert _x("~0 + 1")[1] == [2.0]
    assert _x("1 | 0 & 0")[1] == [True]
    assert _x("1 ~= 2")[1] == [True]


def test_short_circuit_skips_right_operand():
    assert _x("0 && undefined_name")[1] == [False]
    assert _x("1 || undefined_name")[1] == [True]


def test_short_circuit_requires_scalars():
    with pytest.raises(EvalError, match="logical scalar"):
        _x("[1 2] && 1")


def test_nan_to_logical_errors():
    with pytest.raises(Exception, match="NaN"):
        _x("1 & NaN")


def test_unary_not_in_matrix_literal_separates_elements():
    assert _x("[1 ~0 ~1]")[1] == [1.0, 1.0, 0.0]
    assert _x("[1 ~= 0]")[1] == [True]


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("0 && NaN", False),
        ("1 || NaN", True),
        ("1 && -0", False),
        ("0 || -Inf", True),
        ("1 && true(1,1)", True),
        ("false(1,1) || 0", False),
        ("int8(0) || 1", True),
        ("1 && single(2)", True),
        ("0 || (0+1i)", True),
    ],
)
def test_short_circuit_scalar_types(expr, expected):
    dtype, vals = _x(expr)
    assert dtype == np.bool_
    assert vals == [expected]


@pytest.mark.parametrize("expr", ["NaN && 0", "0 || NaN", "1 && (NaN+1i)"])
def test_short_circuit_reached_nan_errors(expr):
    with pytest.raises(EvalError, match="NaN's cannot be converted to logicals"):
        _x(expr)


def test_short_circuit_evaluates_only_reached_operands_once(tmp_path):
    (tmp_path / "probe_short_circuit.m").write_text(
        "function r = probe_short_circuit(tag, v)\n"
        "global probe_count probe_trace; probe_count = probe_count + 1; probe_trace = 10 * probe_trace + tag; r = v;\nend\n",
        encoding="utf-8",
    )
    s = Session.create_default()
    r = ReplSession(s)
    r.run_line(f"addpath('{tmp_path.as_posix()}'); global probe_count probe_trace; probe_count = 0; probe_trace = 0;")
    r.run_line(
        "a = probe_short_circuit(1, 0) && probe_short_circuit(2, 1);"
        "b = probe_short_circuit(3, 1) || probe_short_circuit(4, 0);"
        "c = probe_short_circuit(5, 1) && probe_short_circuit(6, 0);"
        "d = probe_short_circuit(7, 0) || probe_short_circuit(8, 1);"
        "after = probe_count; trace = probe_trace;"
    )
    assert s.workspace.get("after").backend_buffer().item() == 6
    assert s.workspace.get("trace").backend_buffer().item() == 135678
    for name, expected in zip("abcd", (False, True, False, True)):
        result = s.workspace.get(name)
        assert result.matlab_class() == "logical"
        assert result.shape == (1, 1)
        assert result.backend_buffer().item() == expected
