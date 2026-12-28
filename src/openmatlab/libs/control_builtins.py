"""Continuous-time SISO ``tf``, ``feedback``, ``step``, and ``lsim`` (M22)."""

from __future__ import annotations

from typing import Callable, Dict, Sequence

import numpy as np

from openmatlab.numerics.ndarray_value import NDArrayValue
from openmatlab.runtime.cell_value import CellValue
from openmatlab.runtime.lti_value import TfValue, auto_time_grid, feedback_tf, lsim_response, step_response
from openmatlab.runtime.value import Array, Value


def _err(msg, ident=""):
    from openmatlab.runtime.evaluator import EvalError

    return EvalError(msg, ident)


def _col(a) -> NDArrayValue:
    return NDArrayValue(np.asarray(a, dtype=np.float64).reshape(-1, 1))


def _is_cell(v) -> bool:
    return isinstance(v, CellValue)


def _numeric_vector(fn: str, v: Value, *, mimo_id: str, invalid_id: str) -> np.ndarray:
    if _is_cell(v):
        raise _err(f"{fn}: MIMO models are not supported; expected SISO coefficients.", mimo_id)
    if not isinstance(v, Array) or getattr(v, "is_object", False) or getattr(v, "is_string", False):
        raise _err(f"{fn}: coefficients must be real numeric vectors.", invalid_id)
    buf = np.asarray(v.backend_buffer())
    if np.iscomplexobj(buf) and np.any(np.asarray(buf).imag):
        raise _err(f"{fn}: coefficients must be real.", invalid_id)
    arr = np.asarray(buf.real if np.iscomplexobj(buf) else buf, dtype=np.float64)
    if arr.size == 0:
        raise _err(f"{fn}: coefficients must be nonempty.", invalid_id)
    if arr.ndim > 2 or (arr.ndim == 2 and min(arr.shape) > 1):
        raise _err(f"{fn}: MIMO coefficient matrices are not supported; expected SISO.", mimo_id)
    flat = arr.reshape(-1, order="F")
    if not np.all(np.isfinite(flat)):
        raise _err(f"{fn}: coefficients must be finite.", invalid_id)
    return flat


def _scalar_real(fn: str, v: Value, ident: str) -> float:
    if not isinstance(v, Array) or getattr(v, "is_object", False):
        raise _err(f"{fn}: expected a real scalar.", ident)
    buf = np.asarray(v.backend_buffer())
    if np.iscomplexobj(buf) and np.any(buf.imag):
        raise _err(f"{fn}: expected a real scalar.", ident)
    flat = np.asarray(buf.real if np.iscomplexobj(buf) else buf, dtype=np.float64).reshape(-1)
    if flat.size != 1 or not np.isfinite(flat[0]):
        raise _err(f"{fn}: expected a real scalar.", ident)
    return float(flat[0])


def _tf(args: Sequence[Value], *, nargout: int = 1) -> Sequence[Value]:
    if nargout > 1:
        raise _err("tf: too many output arguments.", "OpenMATLAB:tf:InvalidCoefficients")
    if len(args) == 1:
        k = _numeric_vector("tf", args[0], mimo_id="OpenMATLAB:tf:UnsupportedMIMO",
                            invalid_id="OpenMATLAB:tf:InvalidCoefficients")
        if k.size != 1:
            raise _err("tf: tf(k) expects a real scalar gain.", "OpenMATLAB:tf:InvalidCoefficients")
        return (TfValue(k, [1.0]),)
    if len(args) not in (2, 3):
        raise _err("tf: usage tf(num, den) or tf(k).", "OpenMATLAB:tf:InvalidCoefficients")
    if len(args) == 3:
        ts = _scalar_real("tf", args[2], "OpenMATLAB:tf:InvalidCoefficients")
        if ts != 0.0:
            raise _err("tf: only continuous-time models are supported (Ts = 0).",
                       "OpenMATLAB:tf:UnsupportedDiscreteTime")
    num = _numeric_vector("tf", args[0], mimo_id="OpenMATLAB:tf:UnsupportedMIMO",
                          invalid_id="OpenMATLAB:tf:InvalidCoefficients")
    den = _numeric_vector("tf", args[1], mimo_id="OpenMATLAB:tf:UnsupportedMIMO",
                          invalid_id="OpenMATLAB:tf:InvalidCoefficients")
    if not np.any(den):
        raise _err("tf: denominator must be a nonzero polynomial.", "OpenMATLAB:tf:InvalidCoefficients")
    return (TfValue(num, den),)


def _as_lti_or_gain(v: Value) -> Value:
    if isinstance(v, TfValue):
        return v
    if isinstance(v, Array) and not getattr(v, "is_object", False):
        return v
    raise _err("feedback: expected a tf object or a real scalar gain.", "OpenMATLAB:feedback:InvalidArgument")


def _feedback(args: Sequence[Value], *, nargout: int = 1) -> Sequence[Value]:
    if nargout > 1:
        raise _err("feedback: too many output arguments.", "OpenMATLAB:feedback:InvalidArgument")
    if len(args) not in (2, 3):
        raise _err("feedback: usage feedback(G, H) or feedback(G, H, sign).",
                   "OpenMATLAB:feedback:InvalidArgument")
    g = _as_lti_or_gain(args[0])
    h = _as_lti_or_gain(args[1])
    sign = -1.0
    if len(args) == 3:
        sign = _scalar_real("feedback", args[2], "OpenMATLAB:feedback:InvalidArgument")
        if sign not in (-1.0, 1.0):
            raise _err("feedback: sign must be -1 or +1.", "OpenMATLAB:feedback:InvalidArgument")
    return (feedback_tf(g, h, sign),)


def _require_tf(v: Value) -> TfValue:
    if isinstance(v, TfValue):
        return v
    raise _err("step: expected a continuous-time SISO tf object.", "OpenMATLAB:step:InvalidArgument")


def _time_vector(v: Value) -> np.ndarray:
    if not isinstance(v, Array) or getattr(v, "is_object", False):
        raise _err("step: time must be a real numeric vector.", "OpenMATLAB:step:InvalidArgument")
    buf = np.asarray(v.backend_buffer())
    if np.iscomplexobj(buf) and np.any(buf.imag):
        raise _err("step: time must be real.", "OpenMATLAB:step:InvalidArgument")
    t = np.asarray(buf.real if np.iscomplexobj(buf) else buf, dtype=np.float64).reshape(-1, order="F")
    if t.size < 1 or not np.all(np.isfinite(t)):
        raise _err("step: time vector must be nonempty and finite.", "OpenMATLAB:step:InvalidArgument")
    if np.any(t < 0):
        raise _err("step: time vector must be nonnegative.", "OpenMATLAB:step:InvalidArgument")
    if t.size > 1 and not np.all(np.diff(t) > 0):
        raise _err("step: time vector must be strictly monotonically increasing.",
                   "OpenMATLAB:step:InvalidArgument")
    return t


def _current_evaluator():
    from openmatlab.runtime.frames import caller

    return caller(None)


def _plot_step(t: np.ndarray, y: np.ndarray) -> None:
    ev = _current_evaluator()
    if ev is None:
        return
    from openmatlab.libs.graphics_builtins import INTRINSICS

    INTRINSICS["plot"](ev, [_col(t), _col(y)], 0)


def _step(args: Sequence[Value], *, nargout: int = 1) -> Sequence[Value]:
    if not args:
        raise _err("step: not enough input arguments.", "OpenMATLAB:step:InvalidArgument")
    if len(args) >= 2 and isinstance(args[1], TfValue):
        raise _err("step: multiple systems are not supported.", "OpenMATLAB:step:UnsupportedUsage")
    if len(args) > 2:
        raise _err("step: unsupported usage.", "OpenMATLAB:step:UnsupportedUsage")
    sys = _require_tf(args[0])
    if len(args) == 1:
        t = auto_time_grid(sys)
    else:
        v = args[1]
        if isinstance(v, Array) and not getattr(v, "is_object", False) and v.numel() == 1:
            tfinal = _scalar_real("step", v, "OpenMATLAB:step:InvalidArgument")
            t = auto_time_grid(sys, tfinal)
        else:
            t = _time_vector(v)
    y = step_response(sys, t)
    if nargout == 0:
        _plot_step(t, y)
        return ()
    yv, tv = _col(y), _col(t)
    if nargout == 1:
        return (yv,)
    return (yv, tv)


def _lsim_real_vector(name: str, v: Value) -> np.ndarray:
    ident = "OpenMATLAB:lsim:InvalidArgument"
    if _is_cell(v) or not isinstance(v, Array) or getattr(v, "is_object", False) or getattr(v, "is_string", False):
        raise _err(f"lsim: {name} must be a real numeric vector.", ident)
    buf = np.asarray(v.backend_buffer())
    if np.iscomplexobj(buf) and np.any(np.asarray(buf).imag):
        raise _err(f"lsim: {name} must be real.", ident)
    arr = np.asarray(buf.real if np.iscomplexobj(buf) else buf, dtype=np.float64)
    if arr.ndim > 2 or (arr.ndim == 2 and arr.size > 0 and min(arr.shape) > 1):
        raise _err(f"lsim: {name} must be a vector.", ident)
    flat = arr.reshape(-1, order="F")
    if not np.all(np.isfinite(flat)):
        raise _err(f"lsim: {name} must be finite.", ident)
    return flat


def _lsim_check_time(t: np.ndarray) -> None:
    ident = "OpenMATLAB:lsim:InvalidArgument"
    n = int(t.size)
    if n < 2:
        raise _err("lsim: time vector must have at least two samples.", ident)
    if float(t[0]) != 0.0:
        raise _err("lsim: time vector must start at 0.", ident)
    dt = np.diff(t)
    if not np.all(dt > 0):
        raise _err("lsim: time vector must be strictly monotonically increasing.", ident)
    h = float((t[-1] - t[0]) / (n - 1))
    tol = max(1e-9 * h, 8.0 * float(np.spacing(abs(float(t[-1])))))
    if float(np.max(np.abs(dt - h))) > tol:
        raise _err("lsim: time vector must be equally spaced.", ident)


def _lsim(args: Sequence[Value], *, nargout: int = 1) -> Sequence[Value]:
    if nargout > 2:
        raise _err("lsim: too many output arguments.", "OpenMATLAB:lsim:UnsupportedUsage")
    if len(args) < 3:
        raise _err("lsim: usage lsim(sys, u, t).", "OpenMATLAB:lsim:InvalidArgument")
    if len(args) > 3:
        raise _err("lsim: unsupported usage.", "OpenMATLAB:lsim:UnsupportedUsage")
    if not isinstance(args[0], TfValue):
        raise _err("lsim: expected a continuous-time SISO tf object.", "OpenMATLAB:lsim:InvalidArgument")
    u = _lsim_real_vector("u", args[1])
    t = _lsim_real_vector("t", args[2])
    if u.size != t.size:
        raise _err("lsim: u and t must have the same length.", "OpenMATLAB:lsim:InvalidArgument")
    _lsim_check_time(t)
    y = lsim_response(args[0], u, t)
    if nargout == 0:
        _plot_step(t, y)
        return ()
    yv, tv = _col(y), _col(t)
    if nargout == 1:
        return (yv,)
    return (yv, tv)


def register(builtins: Dict[str, Callable]) -> None:
    builtins["tf"] = _tf
    builtins["feedback"] = _feedback
    builtins["step"] = _step
    builtins["lsim"] = _lsim
