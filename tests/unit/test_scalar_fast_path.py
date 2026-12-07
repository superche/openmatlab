"""Scalar eval fast path: same bits as the general numeric rules, less boxing."""

from __future__ import annotations

import numpy as np
import pytest

from openmatlab.host.display import NullDisplay
from openmatlab.numerics.ndarray_value import NDArrayValue
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]


def _run(src: str):
    session = Session.create_default()
    session.display = NullDisplay()
    from openmatlab.host.repl import ReplSession

    ReplSession(session).run_line(src)
    return session.workspace


def _f64(ws, name: str) -> np.ndarray:
    return np.asarray(ws.get(name).backend_buffer(), dtype=np.float64)


def test_scalar_arithmetic_matches_numpy_bits():
    ws = _run("a = (1/3) + (1/7) * 2 - 0.5; b = 2 .^ 10; c = 1 < 2; d = ~(1 > 2);")
    expect = np.array([[(1 / 3) + (1 / 7) * 2 - 0.5]], dtype=np.float64)
    assert _f64(ws, "a").tobytes() == expect.tobytes()
    assert _f64(ws, "b").reshape(-1)[0] == 1024.0
    assert ws.get("c").matlab_class() == "logical" and bool(ws.get("c").backend_buffer())
    assert bool(ws.get("d").backend_buffer())


def test_signed_zero_unary_minus_and_pairwise_max_min():
    ws = _run(
        "a = -0; b = max(-0, 0); c = max(0, -0); d = min(-0, 0); "
        "e = abs(-0); f = max(1, NaN); g = min(NaN, -2);"
    )
    cases = {
        "a": (-0.0, True),
        "b": (-0.0, True),
        "c": (0.0, False),
        "d": (-0.0, True),
        "e": (0.0, False),
    }
    for name, (value, sign) in cases.items():
        got = _f64(ws, name).reshape(-1)[0]
        assert got == value and bool(np.signbit(got)) is sign
    assert _f64(ws, "f").reshape(-1)[0] == 1.0
    assert _f64(ws, "g").reshape(-1)[0] == -2.0


def test_nan_condition_is_true_and_zero_is_false():
    ws = _run("if NaN, t = 1; else, t = 0; end; if 0, z = 1; else, z = 0; end")
    assert _f64(ws, "t").reshape(-1)[0] == 1.0
    assert _f64(ws, "z").reshape(-1)[0] == 0.0


def test_element_store_does_not_alias_a_cell(tmp_path):
    ws = _run("a = zeros(2, 1); c = {a}; a(1) = 5;")
    assert np.array_equal(_f64(ws, "a").reshape(-1), np.array([5.0, 0.0]))
    held = np.asarray(ws.get("c").get(0, 0).backend_buffer()).reshape(-1)
    assert np.array_equal(held, np.array([0.0, 0.0]))
    (tmp_path / "touch.m").write_text("function touch(a)\na(1) = 9;\nend\n", encoding="utf-8")
    session = Session.create_default()
    session.display = NullDisplay()
    session.path.addpath(str(tmp_path))
    from openmatlab.host.repl import ReplSession

    ReplSession(session).run_line("b = zeros(2, 1); touch(b);")
    assert np.array_equal(_f64(session.workspace, "b").reshape(-1), np.array([0.0, 0.0]))


def test_element_store_is_copy_on_write():
    ws = _run(
        "a = zeros(4, 1); b = a; for k = 1:4, a(k) = k; end; "
        "m = zeros(4, 1); m(4) = a(4); for k = 3:-1:1, m(k) = max(a(k), m(k+1)); end"
    )
    assert np.all(_f64(ws, "b") == 0)
    assert np.array_equal(_f64(ws, "a").reshape(-1), np.array([1.0, 2.0, 3.0, 4.0]))
    assert np.array_equal(_f64(ws, "m").reshape(-1), np.array([4.0, 4.0, 4.0, 4.0]))


def test_scalar_log_round_and_isnan_match_the_vector_path():
    ws = _run(
        "v = round([-1.5; -0.5; 0.5; 1.5; -0]); "
        "a = round(-1.5); b = round(-0.5); c = round(0.5); d = round(1.5); e = round(-0); "
        "lv = log([0.3; 2]); la = log(0.3); lb = log(2); "
        "ev = exp([0.2; -4]); ea = exp(0.2); eb = exp(-4); "
        "nz = log(-1); "
        "n1 = isnan(NaN); n0 = isnan(1); i1 = isinf(Inf); f1 = isfinite(1);"
    )
    vec = _f64(ws, "v").reshape(-1)
    for name, k in (("a", 0), ("b", 1), ("c", 2), ("d", 3), ("e", 4)):
        got = _f64(ws, name).reshape(-1)[0]
        assert got == vec[k] and bool(np.signbit(got)) is bool(np.signbit(vec[k]))
    logged = _f64(ws, "lv").reshape(-1)
    assert _f64(ws, "la").tobytes() == np.array([[logged[0]]]).tobytes()
    assert _f64(ws, "lb").tobytes() == np.array([[logged[1]]]).tobytes()
    exped = np.asarray(ws.get("ev").backend_buffer()).reshape(-1)
    assert _f64(ws, "ea").tobytes() == np.array([[float(exped[0])]]).tobytes()
    assert _f64(ws, "eb").tobytes() == np.array([[float(exped[1])]]).tobytes()
    neg = np.asarray(ws.get("nz").backend_buffer()).reshape(-1)[0]
    assert np.iscomplexobj(neg) and neg.imag != 0
    assert bool(ws.get("n1").backend_buffer()) and not bool(ws.get("n0").backend_buffer())
    assert bool(ws.get("i1").backend_buffer()) and bool(ws.get("f1").backend_buffer())


def test_scalar_plus_vector_matches_numpy_bits():
    ws = _run("a = [1; 2; 3]; b = 0.25 + a .* 2 - a(2);")
    expect = 0.25 + np.array([[1.0], [2.0], [3.0]]) * 2 - 2.0
    assert _f64(ws, "b").tobytes() == np.asarray(expect, dtype=np.float64).tobytes()


def test_lazy_scalar_materializes_to_float64():
    value = NDArrayValue.from_f64(-0.0)
    assert value.is_scalar() and value.matlab_class() == "double" and value.shape == (1, 1)
    buf = value.backend_buffer()
    assert buf.shape == (1, 1) and buf.dtype == np.float64 and np.signbit(buf[0, 0])
    assert value.backend_buffer() is buf
