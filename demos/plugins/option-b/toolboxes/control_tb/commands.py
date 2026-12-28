"""Computable continuous-time SISO control commands for the option-b sample."""

from __future__ import annotations

import numpy as np

from openmatlab.libs.control_builtins import _feedback, _step, _tf
from openmatlab.numerics.ndarray_value import NDArrayValue
from openmatlab.runtime.lti_value import TfValue


def _value(x):
    if isinstance(x, (TfValue, NDArrayValue)):
        return x
    a = np.asarray(x, dtype=float)
    if a.ndim == 0:
        a = a.reshape(1, 1)
    elif a.ndim == 1:
        a = a.reshape(1, -1)
    return NDArrayValue(a)


def _tf_cmd(num, den=None):
    if den is None:
        return _tf([_value(num)])[0]
    return _tf([_value(num), _value(den)])[0]


def _step_cmd(sys, t=None):
    args = [_value(sys)] if t is None else [_value(sys), _value(t)]
    y = _step(args, nargout=1)[0]
    return np.asarray(y.backend_buffer(), dtype=float).reshape(-1)


def _feedback_cmd(g, h, sign=-1):
    return _feedback([_value(g), _value(h), _value(sign)])[0]


def register(registry):
    registry["tf"] = _tf_cmd
    registry["step"] = _step_cmd
    registry["feedback"] = _feedback_cmd
