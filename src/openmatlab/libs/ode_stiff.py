"""Clean-room ode15s: variable-step, variable-order NDF 1-5.

The formulas follow the public description in Shampine and Reichelt,
The MATLAB ODE Suite, SIAM J. Sci. Comput. 18 (1997): backward-difference
NDFs, the predictor/corrector identity, the published truncation-error
coefficient, and the R/U step-change matrices. The Jacobian is a column
finite difference. The nonlinear step uses modified Newton iteration.
No SciPy.
"""

from __future__ import annotations

import math
from typing import Callable, List

import numpy as np

from openmatlab.libs import odeopt

_NAME = "ode15s"
_SUPPORTED = frozenset({"AbsTol", "InitialStep", "MaxStep", "Refine", "RelTol"})
_KAPPA = np.array([0.0, -0.1850, -1.0 / 9.0, -0.0823, -0.0415, 0.0])
_GAMMA = np.zeros(6)
for _k in range(1, 6):
    _GAMMA[_k] = _GAMMA[_k - 1] + 1.0 / _k
_MAXORD = 5
_EPS = float(np.finfo(float).eps)
_SQRT_EPS = math.sqrt(_EPS)
_MAX_STEPS = 200000
_SAFETY = 0.955
_GROW_CAP = 1.9


def _fact(j: int) -> float:
    f = 1.0
    for t in range(2, j + 1):
        f *= t
    return f


def _step_change_ru(k: int, rho: float):
    u = np.zeros((k, k))
    r = np.zeros((k, k))
    for j in range(1, k + 1):
        fj = _fact(j)
        for col in range(1, k + 1):
            pu = 1.0
            pr = 1.0
            for m in range(j):
                pu *= m - col
                pr *= m - col * rho
            u[j - 1, col - 1] = pu / fj
            r[j - 1, col - 1] = pr / fj
    return r, u


def _rescale_diffs(dif, k: int, rho: float) -> None:
    if k < 1 or abs(rho - 1.0) <= 8 * _EPS:
        return
    r, u = _step_change_ru(k, rho)
    table = np.column_stack([np.asarray(dif[j], dtype=float).reshape(-1) for j in range(1, k + 1)])
    changed = table @ (r @ u)
    for j in range(1, k + 1):
        dif[j] = changed[:, j - 1]


def _interp_diffs(y, dif, k: int, h: float, t_curr: float, t_eval: float):
    out = np.asarray(y, dtype=float).reshape(-1).copy()
    if k < 1 or h == 0.0:
        return out
    for j in range(1, k + 1):
        prod = 1.0
        for m in range(j):
            prod *= t_eval - (t_curr - m * h)
        out = out + dif[j] * (prod / (_fact(j) * (h ** j)))
    return out


def _wmax(v, wt) -> float:
    if np.size(v) == 0:
        return 0.0
    return float(np.max(np.abs(v) / wt))


def _fd_jacobian(rhs, t, y, f0, thresh):
    n = y.size
    jac = np.empty((n, n))
    for j in range(n):
        dy = _SQRT_EPS * max(abs(float(y[j])), float(thresh[j]), _SQRT_EPS)
        yp = y.copy()
        yp[j] += dy
        jac[:, j] = (rhs(t, yp) - f0) / dy
    return jac


def _atol_vector(atol, n: int):
    a = np.asarray(atol, dtype=float).reshape(-1)
    if a.size == 1:
        return np.full(n, float(a[0]))
    if a.size != n:
        raise odeopt._err(
            f"{_NAME}: AbsTol must be a scalar or a vector of length {n}.",
            f"OpenMATLAB:{_NAME}:AbsTolLength",
        )
    return a


def integrate(rhs: Callable, tspan, y0, rtol, atol, maxstep, h0, refine):
    """Integrate and return (t_column, y_rows). Raises EvalError on failure."""
    tspan = np.asarray(tspan, dtype=float).reshape(-1)
    y = np.asarray(y0, dtype=float).reshape(-1).copy()
    n = int(y.size)
    t0, tf = float(tspan[0]), float(tspan[-1])
    direction = 1.0 if tf >= t0 else -1.0
    span = abs(tf - t0)
    atol_v = _atol_vector(atol, n)
    thresh = atol_v / rtol

    t = t0
    fy = rhs(t, y)
    jac = _fd_jacobian(rhs, t, y, fy, thresh)
    jac_age = 0

    if h0 is None or h0 <= 0:
        wt0 = np.maximum(np.abs(y), thresh)
        d1 = _wmax(fy, wt0)
        jscale = float(np.max(np.sum(np.abs(jac), axis=1))) if n else 0.0
        h = min(maxstep, span)
        if d1 > 0.0:
            h = min(h, (0.8 * math.sqrt(rtol)) / d1)
        if jscale > 0.0:
            h = min(h, 2.0 / jscale)
        h = max(h, 16 * _EPS * max(abs(t), 1.0))
    else:
        h = min(abs(float(h0)), maxstep, span)
    h *= direction

    dif = [np.zeros(n) for _ in range(_MAXORD + 2)]
    dif[0] = y.copy()
    dif[1] = h * fy

    k = 1
    n_hist = 1
    hold = 0
    times: List[float] = [t0]
    states: List[np.ndarray] = [y.copy()]
    out_pts = tspan[1:] if tspan.size > 2 else None
    oi = 0
    steps = 0
    consec_fail = 0

    def hmin_at(tt):
        return 16 * _EPS * max(abs(tt), 1.0)

    def emit(t_left, t_right, y_right, dif_right, k_right, h_right):
        nonlocal oi
        if out_pts is None:
            if refine > 1:
                for r in range(1, refine):
                    tk = t_left + (t_right - t_left) * r / refine
                    times.append(float(tk))
                    states.append(_interp_diffs(y_right, dif_right, k_right, h_right, t_right, tk))
            times.append(float(t_right))
            states.append(np.asarray(y_right, dtype=float).copy())
        else:
            while oi < out_pts.size and direction * (float(out_pts[oi]) - t_right) <= 0:
                tk = float(out_pts[oi])
                if abs(tk - t_right) <= 16 * _EPS * max(1.0, abs(t_right)):
                    states.append(np.asarray(y_right, dtype=float).copy())
                else:
                    states.append(_interp_diffs(y_right, dif_right, k_right, h_right, t_right, tk))
                times.append(tk)
                oi += 1

    def newton(t_new, y_pred, psi, alpha, jac_mat, h_now):
        mat = np.eye(n) - (h_now / alpha) * jac_mat
        y_it = y_pred.copy()
        delta_acc = np.zeros(n)
        prev = None
        delta = np.zeros(n)
        for it in range(7):
            f_it = rhs(t_new, y_it)
            try:
                delta = np.linalg.solve(mat, (h_now / alpha) * f_it - psi - delta_acc)
            except np.linalg.LinAlgError:
                return None, None, False
            if not np.all(np.isfinite(delta)):
                return None, None, False
            delta_acc = delta_acc + delta
            y_it = y_pred + delta_acc
            nd = _wmax(delta, np.maximum(np.abs(y_it), thresh))
            if nd <= 0.05 * rtol:
                return y_it, delta_acc, True
            if prev is not None and prev > 0.0 and nd / prev > 0.95 and it >= 2:
                return y_it, delta_acc, False
            prev = nd
        return y_it, delta_acc, _wmax(delta, np.maximum(np.abs(y_it), thresh)) <= 0.2 * rtol

    def set_h(h_new):
        nonlocal h, hold
        if h_new == h:
            return
        rho = h_new / h
        _rescale_diffs(dif, min(max(n_hist, 1), _MAXORD + 1), rho)
        h = h_new
        hold = 0

    def fail_tol(tt, hh):
        raise odeopt._err(
            f"{_NAME}: integration tolerances not met at t={tt:.16g}, h={hh:.16g}.",
            f"OpenMATLAB:{_NAME}:IntegrationTolNotMet",
        )

    while direction * (tf - t) > 8 * _EPS * max(1.0, abs(tf)):
        steps += 1
        if steps > _MAX_STEPS:
            raise odeopt._err(
                f"{_NAME}: too many steps at t={t:.16g}, h={h:.16g}.",
                f"MATLAB:{_NAME}:TooManySteps",
            )

        remain = tf - t
        if abs(h) > abs(remain):
            set_h(remain)
        if abs(h) > maxstep:
            set_h(direction * maxstep)

        k_use = int(min(k, max(n_hist, 1), _MAXORD))
        kappa = 0.0 if (k_use == 1 and n_hist < 2) else float(_KAPPA[k_use])
        gamma_k = float(_GAMMA[k_use])
        alpha = (1.0 - kappa) * gamma_k

        y_pred = dif[0].copy()
        for j in range(1, k_use + 1):
            y_pred = y_pred + dif[j]
        psi = np.zeros(n)
        for m in range(1, k_use + 1):
            psi = psi + _GAMMA[m] * dif[m]
        psi /= alpha

        t_new = t + h
        y_new, delta_acc, ok = newton(t_new, y_pred, psi, alpha, jac, h)
        if not ok:
            fy = rhs(t, y)
            jac = _fd_jacobian(rhs, t, y, fy, thresh)
            jac_age = 0
            y_new, delta_acc, ok = newton(t_new, y_pred, psi, alpha, jac, h)

        failed = not ok
        err = np.inf
        if ok:
            err_coeff = abs(kappa * gamma_k + 1.0 / (k_use + 1))
            wt = np.maximum(np.maximum(np.abs(y), np.abs(y_new)), thresh)
            err = err_coeff * _wmax(delta_acc, wt)
            if (not np.isfinite(err)) or err > rtol:
                failed = True

        if failed:
            consec_fail += 1
            hmin = hmin_at(t)
            if abs(h) <= hmin * 1.01:
                fail_tol(t, h)
            if ok and np.isfinite(err) and err > 0:
                fac = max(0.1, min(0.5, _SAFETY * (rtol / err) ** (1.0 / (k_use + 1))))
            else:
                fac = 0.25
            h_new = h * fac
            if abs(h_new) < hmin:
                h_new = direction * hmin
            if consec_fail >= 2:
                fy = rhs(t, y)
                k = 1
                n_hist = 1
                dif = [np.zeros(n) for _ in range(_MAXORD + 2)]
                dif[0] = y.copy()
                dif[1] = h_new * fy
                h = h_new
                jac = _fd_jacobian(rhs, t, y, fy, thresh)
                jac_age = 0
                hold = 0
                continue
            set_h(h_new)
            k = k_use - 1 if k_use > 1 else 1
            continue

        consec_fail = 0
        t_old = t
        y, t = y_new, t_new
        new_dif = [np.zeros(n) for _ in range(_MAXORD + 2)]
        new_dif[0] = y.copy()
        max_keep = min(n_hist + 1, _MAXORD + 1)
        new_dif[1] = new_dif[0] - dif[0]
        for j in range(2, max_keep + 1):
            new_dif[j] = new_dif[j - 1] - dif[j - 1]
        dif = new_dif
        n_hist = max_keep
        hold += 1
        jac_age += 1
        emit(t_old, t, y, dif, min(k_use, n_hist), h)

        wt = np.maximum(np.abs(y), thresh)
        if hold >= k_use + 1:
            fac = _SAFETY * (rtol / max(err, 1e-30)) ** (1.0 / (k_use + 1))
            best_k, best_fac = k_use, fac
            if k_use > 1:
                kk = k_use - 1
                kap = float(_KAPPA[kk]) if not (kk == 1 and n_hist < 2) else 0.0
                coeff = abs(kap * float(_GAMMA[kk]) + 1.0 / (kk + 1))
                err_dn = coeff * _wmax(dif[k_use], wt)
                fac_dn = _SAFETY * (rtol / max(err_dn, 1e-30)) ** (1.0 / (kk + 1))
                if fac_dn > 1.15 * best_fac:
                    best_k, best_fac = kk, fac_dn
            if k_use < _MAXORD and n_hist >= k_use + 2:
                kk = k_use + 1
                kap = float(_KAPPA[kk])
                coeff = abs(kap * float(_GAMMA[kk]) + 1.0 / (kk + 1))
                err_up = coeff * _wmax(dif[k_use + 2], wt)
                fac_up = _SAFETY * (rtol / max(err_up, 1e-30)) ** (1.0 / (kk + 1))
                if np.isfinite(fac_up) and fac_up > best_fac:
                    best_k, best_fac = kk, fac_up
            if best_k != k:
                k = best_k
                hold = 0
            best_fac = min(2.0, max(0.5, best_fac))
            if best_fac <= 0.8 or best_fac >= 1.08:
                h_new = h * min(best_fac, _GROW_CAP)
                if abs(h_new) > maxstep:
                    h_new = direction * maxstep
                set_h(h_new)

        if jac_age >= 20:
            fy = rhs(t, y)
            jac = _fd_jacobian(rhs, t, y, fy, thresh)
            jac_age = 0

    if out_pts is not None:
        if abs(times[-1] - tf) > 16 * _EPS * max(1.0, abs(tf)):
            times.append(tf)
            states.append(y.copy())
        else:
            times[-1] = tf
    tt = np.asarray(times, dtype=float).reshape(-1, 1)
    yy = np.vstack(states) if states else np.zeros((0, n))
    return tt, yy


def ode15s(args, *, nargout=2):
    if len(args) < 3:
        raise odeopt._err("Not enough input arguments.", "MATLAB:minrhs")
    fh = args[0]
    opts = odeopt._scalar_option_struct(_NAME, args[3] if len(args) > 3 else None)
    # Own supported set: Mass and Events stay rejected even if another solver
    # later applies either option.
    odeopt._reject_unimplemented_options(_NAME, opts, supported=_SUPPORTED)
    tspan = odeopt._arr(args[1]).reshape(-1)
    y0 = odeopt._arr(args[2]).reshape(-1)
    if tspan.size < 2:
        raise odeopt._err(
            "The time vector TSPAN must have at least two elements.",
            f"MATLAB:{_NAME}:TspanLength",
        )
    if tspan[0] == tspan[-1]:
        raise odeopt._err(
            "The last entry in tspan must be different from the first entry.",
            "MATLAB:odearguments:TspanEndpointsNotDistinct",
        )
    rtol = float(odeopt._applied_option(_NAME, opts, "RelTol", 1e-3))
    atol = odeopt._applied_option(_NAME, opts, "AbsTol", 1e-6)
    if rtol < 100 * _EPS:
        rtol = 100 * _EPS
    refine = int(odeopt._applied_option(_NAME, opts, "Refine", 1))
    if refine < 1:
        refine = 1
    t0, tf = float(tspan[0]), float(tspan[-1])
    maxstep = float(odeopt._applied_option(_NAME, opts, "MaxStep", 0.1 * abs(tf - t0)))
    h_user = float(odeopt._applied_option(_NAME, opts, "InitialStep", 0.0))
    n = int(y0.size)
    # Validate the AbsTol shape before the first RHS call.
    _atol_vector(atol, n)

    def rhs(t, y):
        values = odeopt._callfh(fh, np.array([[t]]), np.asarray(y, dtype=float).reshape(-1, 1)).reshape(-1)
        if values.size != n:
            raise odeopt._err(
                f"{_NAME}: the ODE function must return a column vector of length {n}.",
                "MATLAB:odearguments:SizeIC",
            )
        return values

    tt, yy = integrate(rhs, tspan, y0, rtol, atol, maxstep, h_user, refine)
    if nargout <= 1:
        from openmatlab.runtime.char_value import CharValue
        from openmatlab.runtime.struct_value import StructValue

        return [StructValue.scalar([
            ("solver", CharValue(_NAME)),
            ("x", odeopt._nd(tt.T)),
            ("y", odeopt._nd(yy.T)),
        ])]
    return [odeopt._nd(tt), odeopt._nd(yy)][:nargout]
