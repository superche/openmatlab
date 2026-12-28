"""Continuous-time SISO lsim with FOH matrix-exponential discretisation (M22 Cut 2, #1091)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from openmatlab.host.repl import ReplSession
from openmatlab.libs.control_builtins import _lsim_check_time
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]

ROOT = Path(__file__).resolve().parents[2]
L_ATOL = 1e-10
L7_ATOL = 1e-12


def _ws(code):
    s = Session.create_default()
    ReplSession(s).run_line(code)
    return s, lambda n: s.workspace.get(n)


def _n(v):
    return np.asarray(v.backend_buffer())


def _col(v):
    return _n(v).reshape(-1)


def _ident(expr):
    s, g = _ws(f"try, {expr}; id = 'none'; catch err, id = err.identifier; end")
    return g("id").text


def test_l1_first_order_ramp():
    s, g = _ws("t = linspace(0, 5, 51); [y, tOut] = lsim(tf(1, [1 1]), t, t);")
    y, t = _n(g("y")), _col(g("t"))
    assert list(y.shape) == [51, 1]
    exact = t - 1.0 + np.exp(-t)
    err = float(np.max(np.abs(y.reshape(-1) - exact)))
    assert err <= L_ATOL, err


def test_l2_second_order_ramp():
    s, g = _ws("t = linspace(0, 8, 81); y = lsim(tf(4, [1 2 4]), t, t);")
    y, t = _col(g("y")), _col(g("t"))
    wd = math.sqrt(3.0)
    exact = t - 0.5 + np.exp(-t) * (0.5 * np.cos(wd * t) - (1.0 / (2.0 * math.sqrt(3.0))) * np.sin(wd * t))
    err = float(np.max(np.abs(y - exact)))
    assert err <= L_ATOL, err


def test_l3_feedthrough_ramp():
    s, g = _ws("t = linspace(0, 4, 41); y = lsim(tf([2 1], [1 3]), t, t);")
    y, t = _col(g("y")), _col(g("t"))
    exact = (1.0 / 3.0) * t + 5.0 / 9.0 - (5.0 / 9.0) * np.exp(-3.0 * t)
    err = float(np.max(np.abs(y - exact)))
    assert err <= L_ATOL, err


def test_l4_piecewise_linear_triangle():
    code = (
        "t = linspace(0, 4, 41); u = t; u(t > 1) = 2 - t(t > 1); u(t > 2) = 0;"
        " y = lsim(tf(1, [1 1]), u, t);"
    )
    s, g = _ws(code)
    y, t = _col(g("y")), _col(g("t"))
    exact = np.empty_like(t)
    m1 = t <= 1.0
    m2 = (t > 1.0) & (t <= 2.0)
    m3 = t > 2.0
    exact[m1] = t[m1] - 1.0 + np.exp(-t[m1])
    exact[m2] = 3.0 - t[m2] + (1.0 - 2.0 * math.e) * np.exp(-t[m2])
    exact[m3] = (1.0 + math.exp(-2.0) - 2.0 * math.exp(-1.0)) * np.exp(-(t[m3] - 2.0))
    err = float(np.max(np.abs(y - exact)))
    assert err <= L_ATOL, err


def test_l5_feedback_then_lsim():
    s, g = _ws(
        "T = feedback(tf(3, [1 1]), 1); t = linspace(0, 10, 101); y = lsim(T, t, t);"
    )
    y, t = _col(g("y")), _col(g("t"))
    exact = 0.75 * t - 3.0 / 16.0 + (3.0 / 16.0) * np.exp(-4.0 * t)
    err = float(np.max(np.abs(y - exact)))
    assert err <= L_ATOL, err


def test_l5b_dynamic_feedback_then_lsim():
    s, g = _ws(
        "T2 = feedback(tf(3, [1 1]), tf(1, [1 2])); t = linspace(0, 10, 101); y = lsim(T2, t, t);"
    )
    y, t = _col(g("y")), _col(g("t"))
    w = math.sqrt(2.75)
    exact = -0.12 + 1.2 * t + np.exp(-1.5 * t) * (0.12 * np.cos(w * t) - (1.02 / w) * np.sin(w * t))
    err = float(np.max(np.abs(y - exact)))
    assert err <= L_ATOL, err


def test_l6_constant_input_matches_step():
    cases = (
        ("tf(1, [1 1])", "linspace(0, 5, 51)", lambda t: 1.0 - np.exp(-t)),
        (
            "tf(4, [1 2 4])",
            "linspace(0, 8, 81)",
            lambda t: 1.0 - np.exp(-t) * (np.cos(math.sqrt(3.0) * t) + np.sin(math.sqrt(3.0) * t) / math.sqrt(3.0)),
        ),
        ("tf([2 1], [1 3])", "linspace(0, 4, 41)", lambda t: 1.0 / 3.0 + (5.0 / 3.0) * np.exp(-3.0 * t)),
    )
    for sys, texpr, exact_fn in cases:
        s, g = _ws(
            f"sys = {sys}; t = {texpr}; u = ones(size(t));"
            " ys = step(sys, t); yl = lsim(sys, u, t);"
        )
        t = _col(g("t"))
        ys, yl = _col(g("ys")), _col(g("yl"))
        e_step = float(np.max(np.abs(yl - ys)))
        e_exact = float(np.max(np.abs(yl - exact_fn(t))))
        assert e_step <= L_ATOL, (sys, e_step)
        assert e_exact <= L_ATOL, (sys, e_exact)


def test_l7_static_gain():
    s, g = _ws("t = linspace(0, 3, 16); u = 0.5 * t - 1; y = lsim(tf(2.5), u, t);")
    y, u = _col(g("y")), _col(g("u"))
    err = float(np.max(np.abs(y - 2.5 * u)))
    assert err <= L7_ATOL, err


def test_l8_integrator_ramp():
    s, g = _ws("t = linspace(0, 5, 51); y = lsim(tf(1, [1 0]), t, t);")
    y, t = _col(g("y")), _col(g("t"))
    err = float(np.max(np.abs(y - 0.5 * t * t)))
    assert err <= L_ATOL, err


def test_l9_row_inputs_and_two_outputs():
    s, g = _ws(
        "t = linspace(0, 5, 51); u = t; [y, tOut] = lsim(tf(1, [1 1]), u, t);"
        " sy = size(y); st = size(tOut); same = isequal(tOut(:), t(:));"
    )
    assert list(_n(g("y")).shape) == [51, 1]
    assert list(_n(g("tOut")).shape) == [51, 1]
    assert list(_col(g("sy"))) == [51.0, 1.0]
    assert list(_col(g("st"))) == [51.0, 1.0]
    assert float(_col(g("same"))[0]) == 1.0


def test_lsim_error_identifiers():
    cases = [
        ("lsim(tf(1, [1 1]))", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1], [0 1], 0)", "OpenMATLAB:lsim:UnsupportedUsage"),
        ("lsim(tf(1, [1 1]), [0 1], [0 1], 'foh')", "OpenMATLAB:lsim:UnsupportedUsage"),
        ("lsim(tf(1, [1 1]), tf(1, [1 2]), [0 1], [0 1])", "OpenMATLAB:lsim:UnsupportedUsage"),
        ("[y, tOut, x] = lsim(tf(1, [1 1]), [0 1], [0 1])", "OpenMATLAB:lsim:UnsupportedUsage"),
        ("lsim(1, [0 1], [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1; 2 3], [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), {0, 1}, [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), 'ab', [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), tf(1, [1 1]), [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1+1i], [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 NaN], [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 Inf], [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1 2], [0 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), 1, 0)", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1], [1 2])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1], [-1 0])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1 2], [0 2 1])", "OpenMATLAB:lsim:InvalidArgument"),
        ("lsim(tf(1, [1 1]), [0 1 2], [0 1 3])", "OpenMATLAB:lsim:InvalidArgument"),
    ]
    for expr, ident in cases:
        got = _ident(expr)
        assert got == ident, (expr, got)


def test_lsim_time_check_accepts_long_linspace():
    t = np.linspace(0.0, 10.0, 10_000_000)
    _lsim_check_time(t)


def test_lsim_nargout_zero_does_not_bind_ans():
    pytest.importorskip("matplotlib")
    s = Session.create_default()
    ReplSession(s).run_line("t = linspace(0, 1, 11); lsim(tf(1, [1 1]), t, t);")
    with pytest.raises(KeyError):
        s.workspace.get("ans")


def test_acceptance_script_runs():
    script = (ROOT / "tests" / "acceptance" / "control_lti_cut2.m").read_text(encoding="utf-8")
    s = Session.create_default()
    ReplSession(s).run_line(script)
    err = float(_n(s.workspace.get("maxerr")).reshape(-1)[0])
    assert err <= L_ATOL, err


def test_measured_l1_l8_errors_within_thresholds():
    """Keep measured errors available for the PR table."""
    s, g = _ws(
        "t1 = linspace(0, 5, 51); y1 = lsim(tf(1, [1 1]), t1, t1);"
        "t2 = linspace(0, 8, 81); y2 = lsim(tf(4, [1 2 4]), t2, t2);"
        "t3 = linspace(0, 4, 41); y3 = lsim(tf([2 1], [1 3]), t3, t3);"
        "t4 = linspace(0, 4, 41); u4 = t4; u4(t4 > 1) = 2 - t4(t4 > 1); u4(t4 > 2) = 0;"
        "y4 = lsim(tf(1, [1 1]), u4, t4);"
        "T = feedback(tf(3, [1 1]), 1); tt = linspace(0, 10, 101); y5 = lsim(T, tt, tt);"
        "T2 = feedback(tf(3, [1 1]), tf(1, [1 2])); y5b = lsim(T2, tt, tt);"
        "u6 = ones(size(t1)); y6 = lsim(tf(1, [1 1]), u6, t1); ys6 = step(tf(1, [1 1]), t1);"
        "y7 = lsim(tf(2.5), 0.5 * t1 - 1, t1);"
        "y8 = lsim(tf(1, [1 0]), t1, t1);"
    )
    t1, t2, t3, t4, tt = _col(g("t1")), _col(g("t2")), _col(g("t3")), _col(g("t4")), _col(g("tt"))
    e1 = float(np.max(np.abs(_col(g("y1")) - (t1 - 1.0 + np.exp(-t1)))))
    wd = math.sqrt(3.0)
    e2 = float(np.max(np.abs(_col(g("y2")) - (t2 - 0.5 + np.exp(-t2) * (0.5 * np.cos(wd * t2) - np.sin(wd * t2) / (2.0 * wd))))))
    e3 = float(np.max(np.abs(_col(g("y3")) - (t3 / 3.0 + 5.0 / 9.0 - (5.0 / 9.0) * np.exp(-3.0 * t3)))))
    exact4 = np.empty_like(t4)
    m1, m2, m3 = t4 <= 1.0, (t4 > 1.0) & (t4 <= 2.0), t4 > 2.0
    exact4[m1] = t4[m1] - 1.0 + np.exp(-t4[m1])
    exact4[m2] = 3.0 - t4[m2] + (1.0 - 2.0 * math.e) * np.exp(-t4[m2])
    exact4[m3] = (1.0 + math.exp(-2.0) - 2.0 * math.exp(-1.0)) * np.exp(-(t4[m3] - 2.0))
    e4 = float(np.max(np.abs(_col(g("y4")) - exact4)))
    e5 = float(np.max(np.abs(_col(g("y5")) - (0.75 * tt - 3.0 / 16.0 + (3.0 / 16.0) * np.exp(-4.0 * tt)))))
    w = math.sqrt(2.75)
    e5b = float(np.max(np.abs(_col(g("y5b")) - (-0.12 + 1.2 * tt + np.exp(-1.5 * tt) * (0.12 * np.cos(w * tt) - (1.02 / w) * np.sin(w * tt))))))
    e6 = float(np.max(np.abs(_col(g("y6")) - _col(g("ys6")))))
    e6a = float(np.max(np.abs(_col(g("y6")) - (1.0 - np.exp(-t1)))))
    e7 = float(np.max(np.abs(_col(g("y7")) - 2.5 * (0.5 * t1 - 1.0))))
    e8 = float(np.max(np.abs(_col(g("y8")) - 0.5 * t1 * t1)))
    assert max(e1, e2, e3, e4, e5, e5b, e6, e6a, e8) <= L_ATOL
    assert e7 <= L7_ATOL
