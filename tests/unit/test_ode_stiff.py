"""ode15s stiff NDF solver (M21, References #1090)."""

from __future__ import annotations

import numpy as np
import pytest

from openmatlab.host.repl import ReplSession
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]


def _ws(code):
    session = Session.create_default()
    ReplSession(session).run_line(code)
    return session


def _n(value):
    return np.asarray(value.backend_buffer(), dtype=float)


def _caught(code):
    session = Session.create_default()
    ReplSession(session).run_line(code)
    return session


def test_s1_prothero_robinson_default_and_tight():
    session = _ws(
        "f = @(t, y) -1e4 * (y - cos(t)) - sin(t); "
        "[t, y] = ode15s(f, [0 10], 1); "
        "err = max(abs(y - cos(t))); nstep = numel(t) - 1; "
        "o = odeset('RelTol', 1e-6, 'AbsTol', 1e-9); "
        "[tt, yy] = ode15s(f, [0 10], 1, o); "
        "err2 = max(abs(yy - cos(tt))); nstep2 = numel(tt) - 1;"
    )
    assert float(_n(session.workspace.get("err")).reshape(-1)[0]) <= 1e-3
    assert int(_n(session.workspace.get("nstep")).reshape(-1)[0]) <= 500
    assert float(_n(session.workspace.get("err2")).reshape(-1)[0]) <= 1e-6
    assert int(_n(session.workspace.get("nstep2")).reshape(-1)[0]) <= 500


def test_s2_linear_stiff_endpoint():
    session = _ws(
        "f = @(t, y) [-1e4, 1; 0, -1] * y; "
        "[t, y] = ode15s(f, [0 2], [1; 1]); "
        "y2 = exp(-2); y1 = exp(-2) / 9999 + (1 - 1 / 9999) * exp(-2e4); "
        "err = max(abs(y(end, :)' - [y1; y2])); nstep = numel(t) - 1; "
        "o = odeset('RelTol', 1e-7, 'AbsTol', 1e-10); "
        "[tt, yy] = ode15s(f, [0 2], [1; 1], o); "
        "err2 = max(abs(yy(end, :)' - [y1; y2])); nstep2 = numel(tt) - 1;"
    )
    assert float(_n(session.workspace.get("err")).reshape(-1)[0]) <= 1e-3
    assert int(_n(session.workspace.get("nstep")).reshape(-1)[0]) <= 300
    assert float(_n(session.workspace.get("err2")).reshape(-1)[0]) <= 1e-6
    assert int(_n(session.workspace.get("nstep2")).reshape(-1)[0]) <= 300


def test_s3_robertson_mass_and_step_budget():
    session = _ws(
        "f = @(t, y) [-0.04 * y(1) + 1e4 * y(2) * y(3); "
        "0.04 * y(1) - 1e4 * y(2) * y(3) - 3e7 * y(2)^2; "
        "3e7 * y(2)^2]; "
        "o = odeset('RelTol', 1e-4, 'AbsTol', [1e-6; 1e-10; 1e-6]); "
        "[t, y] = ode15s(f, [0 1e5], [1; 0; 0], o); "
        "mass = max(abs(sum(y, 2) - 1)); nstep = numel(t) - 1; yend = y(end, :); "
        "ot = odeset('RelTol', 1e-7, 'AbsTol', [1e-9; 1e-13; 1e-9]); "
        "[tt, yy] = ode15s(f, [0 1e5], [1; 0; 0], ot); "
        "mass2 = max(abs(sum(yy, 2) - 1)); nstep2 = numel(tt) - 1; "
        "cons = max(abs(y(end, :) - yy(end, :))); yend2 = yy(end, :);"
    )
    yend = _n(session.workspace.get("yend")).reshape(-1)
    yend2 = _n(session.workspace.get("yend2")).reshape(-1)
    assert float(_n(session.workspace.get("mass")).reshape(-1)[0]) <= 1e-6
    assert float(_n(session.workspace.get("mass2")).reshape(-1)[0]) <= 1e-6
    assert 0.0 < float(yend[0]) < 1.0 and 0.0 < float(yend[2]) < 1.0
    assert 0.0 < float(yend2[0]) < 1.0 and 0.0 < float(yend2[2]) < 1.0
    assert float(_n(session.workspace.get("cons")).reshape(-1)[0]) <= 1e-3
    assert int(_n(session.workspace.get("nstep")).reshape(-1)[0]) <= 500
    assert int(_n(session.workspace.get("nstep2")).reshape(-1)[0]) <= 500


def test_s4_van_der_pol_default_completes():
    session = _ws(
        "f = @(t, y) [y(2); 1000 * (1 - y(1)^2) * y(2) - y(1)]; "
        "[t, y] = ode15s(f, [0 3000], [2; 0]); "
        "nstep = numel(t) - 1; amp = max(abs(y(:, 1))); ymin = min(y(:, 1)); "
        "finite = all(isfinite(t)) && all(isfinite(y(:)));"
    )
    assert int(_n(session.workspace.get("nstep")).reshape(-1)[0]) <= 3000
    amp = float(_n(session.workspace.get("amp")).reshape(-1)[0])
    assert 1.95 <= amp <= 2.05
    assert float(_n(session.workspace.get("ymin")).reshape(-1)[0]) < -1.9
    assert float(_n(session.workspace.get("finite")).reshape(-1)[0]) == 1.0
    assert abs(float(_n(session.workspace.get("t")).reshape(-1)[-1]) - 3000.0) <= 1e-8


def test_s5_tspan_sol_reverse_and_unsupported_options():
    session = _ws(
        "[t, y] = ode15s(@(t, y) -y, [0 0.5 1 2], 1); "
        "sol = ode15s(@(t, y) -y, [0 1], 1); "
        "[tb, yb] = ode15s(@(t, y) -y, [2 0], exp(-2)); "
        "same = isequal(t, [0; 0.5; 1; 2]); "
        "back = abs(yb(end) - 1); tend = tb(end); finite = all(isfinite(yb));"
    )
    assert _n(session.workspace.get("t")).reshape(-1).tolist() == [0.0, 0.5, 1.0, 2.0]
    assert session.workspace.get("sol").get("solver").text == "ode15s"
    assert float(_n(session.workspace.get("tend")).reshape(-1)[0]) == 0.0
    assert float(_n(session.workspace.get("finite")).reshape(-1)[0]) == 1.0
    assert np.isfinite(float(_n(session.workspace.get("back")).reshape(-1)[0]))

    for opt, canon in (
        ("odeset('Mass', 1)", "Mass"),
        ("odeset('Events', @(t, y) y)", "Events"),
        ("odeset('Jacobian', 1)", "Jacobian"),
        ("odeset('BDF', 'on')", "BDF"),
    ):
        code = (
            f"try, [t, y] = ode15s(@(t, y) error('integrated'), [0 1], 1, {opt}); "
            "ok = 1; id = ''; msg = ''; catch err, ok = 0; id = err.identifier; msg = err.message; end; "
            "kept = exist('t', 'var') + exist('y', 'var');"
        )
        caught = _caught(code)
        assert _n(caught.workspace.get("ok"))[0, 0] == 0, canon
        assert caught.workspace.get("id").text == "OpenMATLAB:ode15s:UnsupportedOption", canon
        assert f"option '{canon}'" in caught.workspace.get("msg").text, canon
        assert "integrated" not in caught.workspace.get("msg").text, canon
        assert _n(caught.workspace.get("kept"))[0, 0] == 0, canon


def test_ode15s_option_shape_and_off_switches():
    session = _ws(
        "try, ode15s(@(t, y) -y, [0 1], 1, 1); id1 = ''; catch err, id1 = err.identifier; end; "
        "oamb = odeset('RelTol', 1e-4); oamb.reltol = 1e-5; "
        "try, ode15s(@(t, y) -y, [0 1], 1, oamb); "
        "id2 = ''; catch err, id2 = err.identifier; end; "
        "o = odeset('BDF', 'off', 'Stats', 'off', 'NormControl', 'off', "
        "'Vectorized', 'off', 'JConstant', 'off'); "
        "[t, y] = ode15s(@(t, y) -y, [0 1], 1, o); "
        "ok = abs(y(end) - exp(-1)) <= 1e-3;"
    )
    assert session.workspace.get("id1").text == "OpenMATLAB:ode15s:OptionsNotStructure"
    assert session.workspace.get("id2").text == "OpenMATLAB:ode15s:AmbiguousOption"
    assert float(_n(session.workspace.get("ok")).reshape(-1)[0]) == 1.0


def test_ode45_events_still_run_and_mass_still_rejected():
    session = _ws(
        "try, [t, y] = ode45(@(t, y) error('integrated'), [0 1], 1, odeset('Mass', 1)); "
        "id = ''; catch err, id = err.identifier; end; "
        "[te, ye] = ode45(@(t, y) -y, [0 1], 1); "
        "reached = abs(ye(end) - exp(-1)) <= 1e-3;"
    )
    assert session.workspace.get("id").text == "OpenMATLAB:ode45:UnsupportedOption"
    assert float(_n(session.workspace.get("reached")).reshape(-1)[0]) == 1.0
