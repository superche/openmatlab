"""Continuous-time SISO tf / feedback / step (M22 Cut 1, #1091)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from openmatlab.host.repl import ReplSession
from openmatlab.runtime.lti_value import TfValue
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]

ROOT = Path(__file__).resolve().parents[2]
C1_ATOL = 1e-10
C3_Y0_ATOL = 1e-12
C4_COEF_ATOL = 1e-12


def _ws(code):
    s = Session.create_default()
    ReplSession(s).run_line(code)
    return s, lambda n: s.workspace.get(n)


def _n(v):
    return np.asarray(v.backend_buffer())


def _col(v):
    a = _n(v)
    return a.reshape(-1)


def _monic(num, den):
    num = np.asarray(num, dtype=float).reshape(-1)
    den = np.asarray(den, dtype=float).reshape(-1)
    return num / den[0], den / den[0]


def _cell_row(v):
    assert v.matlab_class() == "cell"
    inner = v.get(0, 0)
    return _n(inner).reshape(-1)


def test_c1_first_order_step():
    s, g = _ws("[y, t] = step(tf(1, [1 1]), linspace(0, 5, 51));")
    y, t = _n(g("y")), _n(g("t"))
    assert list(y.shape) == [51, 1] and list(t.shape) == [51, 1]
    exact = 1.0 - np.exp(-t.reshape(-1))
    err = float(np.max(np.abs(y.reshape(-1) - exact)))
    assert err <= C1_ATOL, err


def test_c2_second_order_step():
    s, g = _ws("[y, t] = step(tf(4, [1 2 4]), linspace(0, 8, 81));")
    y, t = _col(g("y")), _col(g("t"))
    wd = math.sqrt(3.0)
    exact = 1.0 - np.exp(-t) * (np.cos(wd * t) + (1.0 / math.sqrt(3.0)) * np.sin(wd * t))
    err = float(np.max(np.abs(y - exact)))
    assert err <= C1_ATOL, err


def test_c3_feedthrough_step():
    s, g = _ws("[y, t] = step(tf([2 1], [1 3]), linspace(0, 4, 41));")
    y, t = _col(g("y")), _col(g("t"))
    exact = 1.0 / 3.0 + (5.0 / 3.0) * np.exp(-3.0 * t)
    err = float(np.max(np.abs(y - exact)))
    assert err <= C1_ATOL, err
    assert abs(float(y[0]) - 2.0) <= C3_Y0_ATOL


def test_c4_feedback_coefficients_and_step():
    code = (
        "G = tf(3, [1 1]); T = feedback(G, 1); H = tf(1, [1 2]); T2 = feedback(G, H);"
        " T3 = feedback(G, 0.2, +1); t = linspace(0, 10, 101);"
        " [y, t] = step(T, t); [y2, t2] = step(T2, t); [y3, t3] = step(T3, t);"
    )
    s, g = _ws(code)
    nT, dT = _monic(_cell_row(g("T").get_prop("Numerator")), _cell_row(g("T").get_prop("Denominator")))
    n2, d2 = _monic(_cell_row(g("T2").get_prop("Numerator")), _cell_row(g("T2").get_prop("Denominator")))
    n3, d3 = _monic(_cell_row(g("T3").get_prop("Numerator")), _cell_row(g("T3").get_prop("Denominator")))
    assert np.max(np.abs(nT - [3.0])) <= C4_COEF_ATOL
    assert np.max(np.abs(dT - [1.0, 4.0])) <= C4_COEF_ATOL
    assert np.max(np.abs(n2 - [3.0, 6.0])) <= C4_COEF_ATOL
    assert np.max(np.abs(d2 - [1.0, 3.0, 5.0])) <= C4_COEF_ATOL
    assert np.max(np.abs(n3 - [3.0])) <= C4_COEF_ATOL
    assert np.max(np.abs(d3 - [1.0, 0.4])) <= C4_COEF_ATOL

    t = np.linspace(0.0, 10.0, 101)
    y, y2, y3 = _col(g("y")), _col(g("y2")), _col(g("y3"))
    assert list(_n(g("y")).shape) == [101, 1]
    assert list(_n(g("t")).shape) == [101, 1]
    e1 = float(np.max(np.abs(y - 0.75 * (1.0 - np.exp(-4.0 * t)))))
    w = math.sqrt(2.75)
    exact2 = 6.0 / 5.0 - np.exp(-1.5 * t) * ((6.0 / 5.0) * np.cos(w * t) - (1.2 / w) * np.sin(w * t))
    e2 = float(np.max(np.abs(y2 - exact2)))
    e3 = float(np.max(np.abs(y3 - 7.5 * (1.0 - np.exp(-0.4 * t)))))
    assert e1 <= C1_ATOL, e1
    assert e2 <= C1_ATOL, e2
    assert e3 <= C1_ATOL, e3


def test_c5_auto_time_grid():
    code = (
        "G1 = tf(1, [1 1]); G2 = tf(4, [1 2 4]);"
        " [y1, t1] = step(G1); [y1f, t1f] = step(G1, 10);"
        " [y2, t2] = step(G2); [y2f, t2f] = step(G2, 10);"
    )
    s, g = _ws(code)
    for yn, tn, exact_fn, tfinal in (
        ("y1", "t1", lambda t: 1.0 - np.exp(-t), None),
        ("y1f", "t1f", lambda t: 1.0 - np.exp(-t), 10.0),
        ("y2", "t2", lambda t: 1.0 - np.exp(-t) * (np.cos(math.sqrt(3.0) * t) + (1.0 / math.sqrt(3.0)) * np.sin(math.sqrt(3.0) * t)), None),
        ("y2f", "t2f", lambda t: 1.0 - np.exp(-t) * (np.cos(math.sqrt(3.0) * t) + (1.0 / math.sqrt(3.0)) * np.sin(math.sqrt(3.0) * t)), 10.0),
    ):
        y, t = _col(g(yn)), _col(g(tn))
        assert t[0] == 0.0
        assert np.all(np.diff(t) > 0)
        assert t.size >= 20
        err = float(np.max(np.abs(y - exact_fn(t))))
        assert err <= C1_ATOL, (tn, err)
        if tfinal is not None:
            assert t[-1] == tfinal


def test_tf_object_properties_class_gain_and_display():
    s, g = _ws("G = tf(1, [1 1]); k = tf(2.5); c = class(G); ts = G.Ts; n = G.Numerator{1}; d = G.Denominator{1};")
    G = g("G")
    assert isinstance(G, TfValue)
    assert g("c").text == "tf"
    assert float(_n(g("ts")).reshape(-1)[0]) == 0.0
    assert list(_cell_row(G.get_prop("Numerator"))) == [1.0]
    assert list(_cell_row(G.get_prop("Denominator"))) == [1.0, 1.0]
    assert list(_col(g("n"))) == [1.0]
    assert list(_col(g("d"))) == [1.0, 1.0]
    assert list(_cell_row(g("k").get_prop("Numerator"))) == [2.5]
    text = G.display_text()
    assert "Continuous-time transfer function." in text


def test_tf_strips_leading_zeros_and_static_gain_step():
    s, g = _ws("G = tf([0 1], [0 1 1]); y = step(tf(4), [0 1 2]);")
    assert list(_cell_row(g("G").get_prop("Numerator"))) == [1.0]
    assert list(_cell_row(g("G").get_prop("Denominator"))) == [1.0, 1.0]
    assert np.allclose(_col(g("y")), [4.0, 4.0, 4.0])


def test_tf_variable_shadows_builtin():
    s, g = _ws("G = tf(1, [1 1]); tf = [1 0 1]; s = sum(tf);")
    assert g("G").matlab_class() == "tf"
    assert float(_n(g("s")).reshape(-1)[0]) == 2.0


def test_error_identifiers():
    cases = [
        ("tf(1, [1 1], 0.1)", "OpenMATLAB:tf:UnsupportedDiscreteTime"),
        ("tf(1, [1 1], -1)", "OpenMATLAB:tf:UnsupportedDiscreteTime"),
        ("tf({1}, {1})", "OpenMATLAB:tf:UnsupportedMIMO"),
        ("tf([1 0; 0 1], [1 1])", "OpenMATLAB:tf:UnsupportedMIMO"),
        ("tf([1 0], 1)", "OpenMATLAB:tf:ImproperTransferFunction"),
        ("tf(1, [0 0])", "OpenMATLAB:tf:InvalidCoefficients"),
        ("tf([], [1 1])", "OpenMATLAB:tf:InvalidCoefficients"),
        ("tf(1+1i, [1 1])", "OpenMATLAB:tf:InvalidCoefficients"),
        ("tf(NaN, 1)", "OpenMATLAB:tf:InvalidCoefficients"),
        ("feedback(tf(1,[1 1]), 1, 0)", "OpenMATLAB:feedback:InvalidArgument"),
        ("feedback(1, -1)", "OpenMATLAB:feedback:AlgebraicLoop"),
        ("step(1, [0 1])", "OpenMATLAB:step:InvalidArgument"),
        ("step(tf(1,[1 1]), 0)", "OpenMATLAB:step:InvalidArgument"),
        ("step(tf(1,[1 1]), [0 2 1])", "OpenMATLAB:step:InvalidArgument"),
        ("step(tf(1,[1 1]), [-1 0 1])", "OpenMATLAB:step:InvalidArgument"),
        ("step(tf(1,[1 1]), tf(1,[1 2]))", "OpenMATLAB:step:UnsupportedUsage"),
    ]
    for expr, ident in cases:
        s, g = _ws(f"try, {expr}; id = 'none'; catch err, id = err.identifier; end")
        assert g("id").text == ident, (expr, g("id").text)


def test_auto_grid_integrator_is_finite():
    s, g = _ws("[y, t] = step(tf(1, [1 0]));")
    y, t = _col(g("y")), _col(g("t"))
    assert np.all(np.isfinite(y)) and np.all(np.isfinite(t))
    assert t[0] == 0.0 and t.size >= 20
    assert np.max(np.abs(y - t)) <= C1_ATOL


def test_step_nargout_zero_does_not_bind_ans():
    pytest.importorskip("matplotlib")
    s = Session.create_default()
    ReplSession(s).run_line("step(tf(1, [1 1]));")
    with pytest.raises(KeyError):
        s.workspace.get("ans")


def test_option_b_plugin_commands_are_numeric():
    import sys

    demo = ROOT / "demos" / "plugins" / "option-b"
    sys.path.insert(0, str(demo))
    from host import load_path

    commands, _, _ = load_path([demo / "toolboxes"])
    G = commands["tf"]([1], [1, 1])
    assert not isinstance(G, str)
    assert G.matlab_class() == "tf"
    t = np.linspace(0.0, 5.0, 51)
    y = np.asarray(commands["step"](G, t), dtype=float).reshape(-1)
    err = float(np.max(np.abs(y - (1.0 - np.exp(-t)))))
    assert err <= C1_ATOL, err
    T = commands["feedback"](G, 1)
    assert T.matlab_class() == "tf"


def test_acceptance_script_runs():
    script = (ROOT / "tests" / "acceptance" / "control_lti_cut1.m").read_text(encoding="utf-8")
    s = Session.create_default()
    ReplSession(s).run_line(script)
    err = float(_n(s.workspace.get("maxerr")).reshape(-1)[0])
    assert err <= C1_ATOL, err


def test_measured_c1_c6_errors_within_thresholds():
    """Keep measured errors available for the PR table."""
    s, g = _ws(
        "[y1, t1] = step(tf(1, [1 1]), linspace(0, 5, 51));"
        "[y2, t2] = step(tf(4, [1 2 4]), linspace(0, 8, 81));"
        "[y3, t3] = step(tf([2 1], [1 3]), linspace(0, 4, 41));"
        "G = tf(3, [1 1]); T = feedback(G, 1); T2 = feedback(G, tf(1, [1 2])); T3 = feedback(G, 0.2, +1);"
        "tt = linspace(0, 10, 101); yf = step(T, tt); y2f = step(T2, tt); y3f = step(T3, tt);"
        "[ya, ta] = step(tf(1,[1 1])); [yb, tb] = step(tf(4,[1 2 4]), 10);"
    )
    t1, t2, t3 = _col(g("t1")), _col(g("t2")), _col(g("t3"))
    e1 = float(np.max(np.abs(_col(g("y1")) - (1.0 - np.exp(-t1)))))
    wd = math.sqrt(3.0)
    e2 = float(np.max(np.abs(_col(g("y2")) - (1.0 - np.exp(-t2) * (np.cos(wd * t2) + np.sin(wd * t2) / wd)))))
    e3 = float(np.max(np.abs(_col(g("y3")) - (1.0 / 3.0 + (5.0 / 3.0) * np.exp(-3.0 * t3)))))
    tt = np.linspace(0.0, 10.0, 101)
    e4a = float(np.max(np.abs(_col(g("yf")) - 0.75 * (1.0 - np.exp(-4.0 * tt)))))
    w = math.sqrt(2.75)
    exact2 = 1.2 - np.exp(-1.5 * tt) * (1.2 * np.cos(w * tt) - (1.2 / w) * np.sin(w * tt))
    e4b = float(np.max(np.abs(_col(g("y2f")) - exact2)))
    e4c = float(np.max(np.abs(_col(g("y3f")) - 7.5 * (1.0 - np.exp(-0.4 * tt)))))
    ta, tb = _col(g("ta")), _col(g("tb"))
    e5a = float(np.max(np.abs(_col(g("ya")) - (1.0 - np.exp(-ta)))))
    e5b = float(np.max(np.abs(_col(g("yb")) - (1.0 - np.exp(-tb) * (np.cos(wd * tb) + np.sin(wd * tb) / wd)))))
    assert max(e1, e2, e3, e4a, e4b, e4c, e5a, e5b) <= C1_ATOL
    assert abs(float(_col(g("y3"))[0]) - 2.0) <= C3_Y0_ATOL
    assert tb[-1] == 10.0
