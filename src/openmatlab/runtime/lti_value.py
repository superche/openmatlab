"""Continuous-time SISO transfer-function value (M22 Cut 1).

``TfValue`` is a runtime object like ``TableValue``: ``class(G)`` is ``'tf'``,
``G.Numerator`` / ``G.Denominator`` are 1-by-1 cells of row vectors, and
``G.Ts`` is 0. Coefficients are stored after stripping leading zeros; monic
normalisation happens at evaluation.
"""

from __future__ import annotations

from typing import Sequence, Tuple

import numpy as np

from openmatlab.numerics.ndarray_value import NDArrayValue
from openmatlab.runtime.cell_value import CellValue


def _err(msg, ident=""):
    from openmatlab.runtime.evaluator import EvalError

    return EvalError(msg, ident)


def _row(coeffs: np.ndarray) -> NDArrayValue:
    a = np.asarray(coeffs, dtype=np.float64).reshape(1, -1)
    return NDArrayValue(a)


def _cell_row(coeffs: np.ndarray) -> CellValue:
    return CellValue(rows=((_row(coeffs),),))


def strip_leading(coeffs: Sequence[float]) -> np.ndarray:
    c = np.asarray(coeffs, dtype=np.float64).reshape(-1)
    if c.size == 0:
        return c
    i = 0
    while i < c.size - 1 and c[i] == 0.0:
        i += 1
    return c[i:].copy()


def poly_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.convolve(np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64))


def poly_add(a: np.ndarray, b: np.ndarray, sign: float = 1.0) -> np.ndarray:
    a = np.asarray(a, dtype=np.float64).reshape(-1)
    b = np.asarray(b, dtype=np.float64).reshape(-1)
    n = max(a.size, b.size)
    out = np.zeros(n, dtype=np.float64)
    out[-a.size :] += a
    out[-b.size :] += sign * b
    return out


def poly_is_zero(p: np.ndarray) -> bool:
    p = np.asarray(p, dtype=np.float64).reshape(-1)
    return p.size == 0 or not np.any(p)


class TfValue:
    """Continuous-time proper SISO transfer function."""

    is_object = True
    is_lti = True

    def __init__(self, num: Sequence[float], den: Sequence[float]):
        num_a = strip_leading(num)
        den_a = strip_leading(den)
        if den_a.size == 0 or poly_is_zero(den_a):
            raise _err("tf: denominator must be a nonzero polynomial.", "OpenMATLAB:tf:InvalidCoefficients")
        if num_a.size == 0:
            raise _err("tf: numerator must be a nonempty numeric vector.", "OpenMATLAB:tf:InvalidCoefficients")
        if not np.all(np.isfinite(num_a)) or not np.all(np.isfinite(den_a)):
            raise _err("tf: coefficients must be finite real numbers.", "OpenMATLAB:tf:InvalidCoefficients")
        if num_a.size > den_a.size:
            raise _err(
                "tf: improper transfer functions are not supported (need deg(num) <= deg(den)).",
                "OpenMATLAB:tf:ImproperTransferFunction",
            )
        self.num = num_a
        self.den = den_a
        self.ts = 0.0

    def matlab_class(self) -> str:
        return "tf"

    @property
    def shape(self) -> Tuple[int, int]:
        return (1, 1)

    @property
    def ndim(self) -> int:
        return 2

    def numel(self) -> int:
        return 1

    def is_scalar(self) -> bool:
        return True

    def get_prop(self, name: str):
        if name == "Numerator":
            return _cell_row(self.num)
        if name == "Denominator":
            return _cell_row(self.den)
        if name == "Ts":
            return NDArrayValue(np.array([[0.0]]))
        raise _err(
            f"Unrecognized property '{name}' for class 'tf'.",
            "MATLAB:noSuchMethodOrField",
        )

    def binop(self, op, other, reflected):
        return NotImplemented

    def index(self, args):
        raise _err("Indexing is not supported for class 'tf'.", "OpenMATLAB:tf:UnsupportedMIMO")

    def assign(self, args, value):
        raise _err("Indexed assignment is not supported for class 'tf'.", "OpenMATLAB:tf:UnsupportedMIMO")

    def display_text(self) -> str:
        num = _format_poly(self.num)
        den = _format_poly(self.den)
        width = max(len(num), len(den), 1)
        bar = "-" * width
        return f"  {num.center(width)}\n  {bar}\n  {den.center(width)}\n\nContinuous-time transfer function."

    def monic(self) -> Tuple[np.ndarray, np.ndarray]:
        lead = float(self.den[0])
        return self.num / lead, self.den / lead


def _format_poly(c: np.ndarray) -> str:
    c = np.asarray(c, dtype=np.float64).reshape(-1)
    deg = c.size - 1
    parts = []
    for i, coef in enumerate(c):
        p = deg - i
        if coef == 0.0 and p != 0:
            continue
        if p == 0:
            parts.append(f"{coef:g}")
            continue
        mag = "" if abs(coef) == 1.0 else f"{abs(coef):g} "
        sp = "s" if p == 1 else f"s^{p}"
        term = f"{mag}{sp}"
        if not parts:
            parts.append(term if coef > 0 else f"-{term}")
        else:
            parts.append(("+ " if coef > 0 else "- ") + term)
    return " ".join(parts) if parts else "0"


def as_tf(v) -> TfValue:
    if isinstance(v, TfValue):
        return v
    if hasattr(v, "backend_buffer") and not getattr(v, "is_object", False):
        buf = np.asarray(v.backend_buffer())
        if np.iscomplexobj(buf) and np.any(np.imag(buf)):
            raise _err("feedback: complex gains are not supported.", "OpenMATLAB:feedback:InvalidArgument")
        flat = np.asarray(buf, dtype=np.float64).reshape(-1)
        if flat.size != 1 or not np.isfinite(flat[0]):
            raise _err("feedback: expected a tf object or a real scalar gain.", "OpenMATLAB:feedback:InvalidArgument")
        return TfValue([float(flat[0])], [1.0])
    raise _err("feedback: expected a tf object or a real scalar gain.", "OpenMATLAB:feedback:InvalidArgument")


def feedback_tf(g, h, sign: float = -1.0) -> TfValue:
    G, H = as_tf(g), as_tf(h)
    num = poly_mul(G.num, H.den)
    den = poly_add(poly_mul(G.den, H.den), poly_mul(G.num, H.num), sign=-sign)
    den = strip_leading(den) if den.size else den
    num = strip_leading(num) if num.size else num
    if poly_is_zero(den):
        raise _err(
            "feedback: algebraic loop is singular (feedback-loop denominator is identically zero).",
            "OpenMATLAB:feedback:AlgebraicLoop",
        )
    if num.size == 0:
        num = np.array([0.0])
    return TfValue(num, den)


def _controllable(sys: TfValue):
    num, den = sys.monic()
    n = int(den.size - 1)
    if n == 0:
        return None, None, None, float(num[0])
    if num.size < n + 1:
        num = np.concatenate([np.zeros(n + 1 - num.size), num])
    A = np.zeros((n, n), dtype=np.float64)
    if n > 1:
        A[:-1, 1:] = np.eye(n - 1)
    A[-1, :] = -den[:0:-1]
    B = np.zeros(n, dtype=np.float64)
    B[-1] = 1.0
    D = float(num[0])
    C = (num[1:] - D * den[1:])[::-1]
    return A, B, C, D


def auto_time_grid(sys: TfValue, tfinal: float | None = None) -> np.ndarray:
    """Nonnegative strictly increasing grid with t(1)=0 and numel>=20."""
    if tfinal is not None:
        if not np.isfinite(tfinal) or tfinal <= 0:
            raise _err("step: Tfinal must be a positive finite scalar.", "OpenMATLAB:step:InvalidArgument")
        npts = max(50, 20)
        return np.linspace(0.0, float(tfinal), npts)

    _, den = sys.monic()
    n = den.size - 1
    if n == 0:
        return np.linspace(0.0, 1.0, 50)

    poles = np.roots(den)
    re = np.real(poles)
    imag = np.abs(np.imag(poles))
    decaying = re < -1e-10
    imag_max = float(np.max(imag)) if imag.size else 0.0
    if poles.size and bool(np.all(decaying)):
        slow = float(-np.max(re))
        t_end = 7.0 / slow if slow > 0 else 10.0
        if imag_max > 1e-10:
            t_end = max(t_end, 8.0 * np.pi / imag_max)
        t_end = float(min(max(t_end, 1.0), 60.0))
    else:
        t_end = 10.0
        if imag_max > 1e-10:
            t_end = max(10.0, 8.0 * np.pi / imag_max)
        if not np.all(np.isfinite(poles)):
            t_end = 10.0
    mag = float(np.max(np.abs(poles))) if poles.size else 1.0
    mag = max(mag, 1e-6)
    npts = int(max(50, min(2000, np.ceil(t_end * mag * 10.0))))
    npts = max(npts, 20)
    return np.linspace(0.0, t_end, npts)


def step_response(sys: TfValue, t: np.ndarray) -> np.ndarray:
    """Exact ZOH sample of the unit-step response at the times in ``t``."""
    from openmatlab.numerics.numpy_backend import expm

    t = np.asarray(t, dtype=np.float64).reshape(-1)
    A, B, C, D = _controllable(sys)
    if A is None:
        return np.full(t.size, D, dtype=np.float64)

    n = A.shape[0]
    M = np.zeros((n + 1, n + 1), dtype=np.float64)
    M[:n, :n] = A
    M[:n, n] = B
    x = np.zeros(n, dtype=np.float64)
    y = np.empty(t.size, dtype=np.float64)
    cache_h = None
    Ad = Bd = None

    def advance(state, h):
        nonlocal cache_h, Ad, Bd
        if h == 0.0:
            return state
        if cache_h is None or h != cache_h:
            E = np.asarray(expm(M * h), dtype=np.float64)
            Ad = E[:n, :n]
            Bd = E[:n, n]
            cache_h = h
        return Ad @ state + Bd

    tprev = 0.0
    if t[0] > 0.0:
        x = advance(x, float(t[0]))
        tprev = float(t[0])
    y[0] = float(C @ x + D)
    for k in range(1, t.size):
        h = float(t[k] - tprev)
        x = advance(x, h)
        y[k] = float(C @ x + D)
        tprev = float(t[k])
    return y


def lsim_response(sys: TfValue, u: np.ndarray, t: np.ndarray) -> np.ndarray:
    """FOH sample of the zero-state response on an equally spaced grid.

    On each interval the input is the straight line between samples. The
    discretisation is one matrix exponential of the (n+2)-by-(n+2) augmented
    plant; ``h`` is constant, so that exponential is formed once.
    """
    from openmatlab.numerics.numpy_backend import expm

    u = np.asarray(u, dtype=np.float64).reshape(-1)
    t = np.asarray(t, dtype=np.float64).reshape(-1)
    A, B, C, D = _controllable(sys)
    if A is None:
        return np.asarray(D * u, dtype=np.float64)

    n = int(A.shape[0])
    h = float((t[-1] - t[0]) / (t.size - 1))
    M = np.zeros((n + 2, n + 2), dtype=np.float64)
    M[:n, :n] = A
    M[:n, n] = B
    M[n, n + 1] = 1.0
    E = np.asarray(expm(M * h), dtype=np.float64)
    Ad = E[:n, :n]
    gamma0 = E[:n, n]
    gamma1 = E[:n, n + 1]
    x = np.zeros(n, dtype=np.float64)
    y = np.empty(t.size, dtype=np.float64)
    last = t.size - 1
    for k in range(t.size):
        uk = float(u[k])
        y[k] = float(C @ x + D * uk)
        if k < last:
            slope = (float(u[k + 1]) - uk) / h
            x = Ad @ x + gamma0 * uk + gamma1 * slope
    return y
