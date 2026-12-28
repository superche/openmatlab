"""Nonsingular Mass matrix on ode45 and ode23 (#1089)."""

from __future__ import annotations

import numpy as np
import pytest

from openmatlab.host.repl import ReplSession
from openmatlab.libs.odeopt import (
    _DEFAULT_SOLVER_OPTIONS,
    _SOLVER_SUPPORTED_OPTIONS,
    _reject_unimplemented_options,
)
from openmatlab.runtime.session import Session
from openmatlab.runtime.struct_value import StructValue
from openmatlab.numerics.ndarray_value import NDArrayValue

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]

# Cut thresholds: default 1e-3, tight 1e-7, A5 1e-5, events 1e-3.
_DEFAULT_ATOL = 1e-3
_TIGHT_ATOL = 1e-7
_A5_ATOL = 1e-5
_EVENT_ATOL = 1e-3


def _ws(code):
    s = Session.create_default()
    ReplSession(s).run_line(code)
    return lambda n: s.workspace.get(n)


def _caught(code):
    s = Session.create_default()
    ReplSession(s).run_line(code)
    return s


def _n(v):
    return np.asarray(v.backend_buffer())


def _col(v):
    return _n(v).reshape(-1)


def _event_path(tmp_path):
    (tmp_path / "cross_down.m").write_text(
        "function [value, isterminal, direction] = cross_down(~, y)\n"
        "value = y(1);\nisterminal = 1;\ndirection = -1;\nend\n"
    )
    return f"addpath('{tmp_path}');"


def test_solver_option_sets_keep_mass_off_the_default():
    """Mass is opted in per solver. The default set used by an unlisted name has no Mass."""
    assert "Mass" in _SOLVER_SUPPORTED_OPTIONS["ode45"]
    assert "Mass" in _SOLVER_SUPPORTED_OPTIONS["ode23"]
    assert "MStateDependence" in _SOLVER_SUPPORTED_OPTIONS["ode45"]
    assert "Mass" not in _DEFAULT_SOLVER_OPTIONS
    assert "MStateDependence" not in _DEFAULT_SOLVER_OPTIONS
    opts = StructValue.scalar([("Mass", NDArrayValue(np.eye(2)))])
    with pytest.raises(Exception) as caught:
        _reject_unimplemented_options("ode15s", opts)
    err = caught.value
    assert getattr(err, "identifier", "") == "OpenMATLAB:ode15s:UnsupportedOption"
    assert "option 'Mass'" in str(err)


def test_a1_constant_coupled_mass():
    """A1: M y' = -M y, y(0)=[1;2], y(t)=[e^{-t}; 2e^{-t}]."""
    exact = np.array([np.exp(-2.0), 2.0 * np.exp(-2.0)])
    for solver in ("ode45", "ode23"):
        g = _ws(
            "M = [2 1; 1 3]; o = odeset('Mass', M); "
            f"[t, y] = {solver}(@(t, y) -M*y, [0 2], [1; 2], o);"
        )
        err = float(np.max(np.abs(_n(g("y"))[-1] - exact)))
        assert err <= _DEFAULT_ATOL, (solver, err)
    g = _ws(
        "M = [2 1; 1 3]; o = odeset('Mass', M, 'RelTol', 1e-9, 'AbsTol', 1e-12); "
        "[t, y] = ode45(@(t, y) -M*y, [0 2], [1; 2], o);"
    )
    err = float(np.max(np.abs(_n(g("y"))[-1] - exact)))
    assert err <= _TIGHT_ATOL, err


def test_constant_diagonal_mass_changes_the_analytic_solution():
    """Ignoring M = diag(2, 4) on f = -y misses y = [e^{-t/2}; e^{-t/4}]."""
    exact = np.array([np.exp(-1.0), np.exp(-0.5)])
    ignored = np.array([np.exp(-2.0), np.exp(-2.0)])
    assert float(np.max(np.abs(ignored - exact))) > _DEFAULT_ATOL
    for solver in ("ode45", "ode23"):
        g = _ws(
            "M = diag([2 4]); o = odeset('Mass', M); "
            f"[t, y] = {solver}(@(t, y) -y, [0 2], [1; 1], o);"
        )
        got = _n(g("y"))[-1]
        err = float(np.max(np.abs(got - exact)))
        assert err <= _DEFAULT_ATOL, (solver, err, got)
        assert float(np.max(np.abs(got - ignored))) > _DEFAULT_ATOL, (solver, got)
    g = _ws(
        "M = diag([2 4]); o = odeset('Mass', M, 'RelTol', 1e-9, 'AbsTol', 1e-12); "
        "[t, y] = ode45(@(t, y) -y, [0 2], [1; 1], o);"
    )
    err = float(np.max(np.abs(_n(g("y"))[-1] - exact)))
    assert err <= _TIGHT_ATOL, err


def test_a2_mass_with_terminal_event(tmp_path):
    """A2: coupled oscillator with Mass and a terminal event at pi/2."""
    pre = _event_path(tmp_path)
    for solver in ("ode45", "ode23"):
        g = _ws(
            pre
            + "M = diag([2 1]); A = [0 2; -1 0]; "
            "o = odeset('Mass', M, 'RelTol', 1e-3, 'AbsTol', 1e-6, 'Events', @cross_down); "
            f"[t, y, te, ye, ie] = {solver}(@(t, y) A*y, [0 pi], [1; 0], o);"
        )
        te, ye, ie = _col(g("te")), _n(g("ye")).reshape(-1), _col(g("ie"))
        t = _col(g("t"))
        assert abs(float(te[0]) - np.pi / 2) <= _EVENT_ATOL
        assert float(np.max(np.abs(ye - np.array([0.0, -1.0])))) <= _EVENT_ATOL
        assert ie.tolist() == [1.0]
        assert float(t[-1]) < np.pi


def test_a3_time_dependent_mass():
    """A3: (1+t) y' = -y, MStateDependence='none', y(3)=0.25."""
    for solver in ("ode45", "ode23"):
        g = _ws(
            "o = odeset('Mass', @(t) 1+t, 'MStateDependence', 'none'); "
            f"[t, y] = {solver}(@(t, y) -y, [0 3], 1, o);"
        )
        err = abs(float(_col(g("y"))[-1]) - 0.25)
        assert err <= _DEFAULT_ATOL, (solver, err)
    g = _ws(
        "o = odeset('Mass', @(t) 1+t, 'MStateDependence', 'none', "
        "'RelTol', 1e-9, 'AbsTol', 1e-12); "
        "[t, y] = ode45(@(t, y) -y, [0 3], 1, o);"
    )
    err = abs(float(_col(g("y"))[-1]) - 0.25)
    assert err <= _TIGHT_ATOL, err


def test_a4_state_dependent_mass():
    """A4: default MStateDependence='weak', y(2)=[e^{-2}; e^{-4}]."""
    setup = (
        "Mass = @(t, y) [1 0; 0 1+y(1)^2]; "
        "f = @(t, y) [-y(1); -2*y(1)^2*(1+y(1)^2)]; "
    )
    exact = np.array([np.exp(-2.0), np.exp(-4.0)])
    for solver in ("ode45", "ode23"):
        g = _ws(setup + f"o = odeset('Mass', Mass); [t, y] = {solver}(f, [0 2], [1; 1], o);")
        err = float(np.max(np.abs(_n(g("y"))[-1] - exact)))
        assert err <= _DEFAULT_ATOL, (solver, err)
    g = _ws(
        setup
        + "o = odeset('Mass', Mass, 'MStateDependence', 'weak', 'RelTol', 1e-9, 'AbsTol', 1e-12); "
        "[t, y] = ode45(f, [0 2], [1; 1], o);"
    )
    err = float(np.max(np.abs(_n(g("y"))[-1] - exact)))
    assert err <= _TIGHT_ATOL, err


def test_a5_nondiagonal_state_dependent_manufactured_solution():
    """A5: max global error against y*=[sin t; cos t] at RelTol=1e-6."""
    g = _ws(
        "Mass = @(t, y) [2+cos(y(2)) 1; 1 2]; "
        "f = @(t, y) Mass(t, y) * [cos(t); -sin(t)]; "
        "o = odeset('Mass', Mass, 'RelTol', 1e-6, 'AbsTol', 1e-9); "
        "[t, y] = ode45(f, [0 2], [0; 1], o);"
    )
    t = _col(g("t"))
    y = _n(g("y"))
    exact = np.column_stack([np.sin(t), np.cos(t)])
    err = float(np.max(np.abs(y - exact)))
    assert err <= _A5_ATOL, err


def test_mass_tspan_refine_and_sol_struct():
    """Mass stays compatible with tspan output, Refine, and the sol struct."""
    g = _ws(
        "M = [2 1; 1 3]; o = odeset('Mass', M); "
        "[tv, yv] = ode45(@(t, y) -M*y, 0:0.5:2, [1; 2], o); "
        "sol = ode45(@(t, y) -M*y, [0 2], [1; 2], o); "
        "[tr, yr] = ode45(@(t, y) -M*y, [0 2], [1; 2], odeset('Mass', M, 'Refine', 1)); "
        "[td, yd] = ode45(@(t, y) -M*y, [0 2], [1; 2], o);"
    )
    tv = _col(g("tv"))
    assert tv.tolist() == [0.0, 0.5, 1.0, 1.5, 2.0]
    exact = np.array([np.exp(-2.0), 2.0 * np.exp(-2.0)])
    assert float(np.max(np.abs(_n(g("yv"))[-1] - exact))) <= _DEFAULT_ATOL
    assert set(g("sol").fields) == {"solver", "x", "y"}
    assert g("sol").get("solver").text == "ode45"
    assert _n(g("tr")).shape[0] < _n(g("td")).shape[0]
    assert float(np.max(np.abs(_n(g("yd"))[-1] - exact))) <= _DEFAULT_ATOL


def test_empty_mass_matches_no_mass_and_identity_mass():
    g = _ws(
        "[t0, y0] = ode45(@(t, y) -y, [0 1], 1); "
        "[t1, y1] = ode45(@(t, y) -y, [0 1], 1, odeset('Mass', [])); "
        "[t2, y2] = ode45(@(t, y) -y, [0 1], 1, odeset('Mass', 1)); "
        "[u0, z0] = ode23(@(t, y) -y, [0 1], 1); "
        "[u1, z1] = ode23(@(t, y) -y, [0 1], 1, odeset('Mass', []));"
    )
    assert np.allclose(_n(g("t1")), _n(g("t0"))) and np.allclose(_n(g("y1")), _n(g("y0")))
    assert np.allclose(_n(g("t2")), _n(g("t0"))) and np.allclose(_n(g("y2")), _n(g("y0")))
    assert np.allclose(_n(g("u1")), _n(g("u0"))) and np.allclose(_n(g("z1")), _n(g("z0")))


def test_a6_error_paths_do_not_bind_outputs():
    """A6: specified identifiers, and t/y stay unbound."""
    cases = (
        ("ode45", "[1; 1]", "odeset('Mass', [1 1; 1 1])", "SingularMassMatrix"),
        ("ode23", "[1; 1]", "odeset('Mass', [1 1; 1 1+1e-16])", "SingularMassMatrix"),
        ("ode45", "[1; 1]", "odeset('Mass', [1 0 0; 0 1 0])", "InvalidMass"),
        ("ode23", "[1; 1]", "odeset('Mass', [1+1i 0; 0 1])", "InvalidMass"),
        ("ode45", "[1; 1]", "odeset('Mass', [1 NaN; 0 1])", "InvalidMass"),
        ("ode23", "1", "odeset('Mass', 'nope')", "InvalidMass"),
        ("ode45", "[1; 1]", "odeset('Mass', eye(2), 'MStateDependence', 'strong')", "UnsupportedOption"),
        ("ode23", "1", "odeset('MStateDependence', 'maybe')", "InvalidMass"),
        ("ode45", "[1; 1]", "odeset('Mass', eye(2), 'MassSingular', 'yes')", "UnsupportedOption"),
        ("ode23", "[1; 1]", "odeset('Mass', eye(2), 'NonNegative', 1)", "UnsupportedOption"),
        ("ode45", "1", "odeset('MvPattern', 1)", "UnsupportedOption"),
        ("ode23", "1", "odeset('InitialSlope', 0)", "UnsupportedOption"),
        ("ode45", "[1; 1]", "odeset('Mass', @(t, y) [1 1; 1 1])", "SingularMassMatrix"),
    )
    for solver, y0, opt, kind in cases:
        rhs = "@(t, y) -y" if "@(t, y)" in opt else "@(t, y) error('integrated')"
        code = (
            f"try, [t, y] = {solver}({rhs}, [0 1], {y0}, {opt}); "
            "ok = 1; id = ''; msg = ''; catch err, ok = 0; id = err.identifier; msg = err.message; end; "
            "kept = exist('t', 'var') + exist('y', 'var');"
        )
        s = _caught(code)
        assert _n(s.workspace.get("ok"))[0, 0] == 0, (solver, opt)
        assert s.workspace.get("id").text == f"OpenMATLAB:{solver}:{kind}", (
            solver,
            opt,
            s.workspace.get("id").text,
            s.workspace.get("msg").text,
        )
        assert _n(s.workspace.get("kept"))[0, 0] == 0, (solver, opt)
        if kind == "UnsupportedOption":
            assert "integrated" not in s.workspace.get("msg").text, (solver, opt)


def test_mass_alias_conflict_is_ambiguous():
    s = _caught(
        "o = odeset(); o.Mass = eye(2); o.mass = 2*eye(2); "
        "try, [t, y] = ode45(@(t, y) error('integrated'), [0 1], [1; 1], o); "
        "ok = 1; id = ''; catch err, ok = 0; id = err.identifier; end; "
        "kept = exist('t', 'var') + exist('y', 'var');"
    )
    assert s.workspace.get("id").text == "OpenMATLAB:ode45:AmbiguousOption"
    assert _n(s.workspace.get("kept"))[0, 0] == 0


def test_mass_shape_is_part_of_alias_equality():
    """eye(2) and the flattened row [1 0 0 1] are different Mass values."""
    s = _caught(
        "o = odeset(); o.Mass = eye(2); o.mass = [1 0 0 1]; "
        "try, [t, y] = ode45(@(t, y) -y, [0 1], [1; 1], o); "
        "ok = 1; id = ''; catch err, ok = 0; id = err.identifier; end;"
    )
    assert s.workspace.get("id").text == "OpenMATLAB:ode45:AmbiguousOption"
