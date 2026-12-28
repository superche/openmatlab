"""Concrete Array value backed by numpy.ndarray (optional dependency)."""

from __future__ import annotations

from typing import Any, Tuple

import numpy as np


class NDArrayValue:
    """LSP-friendly Array: exposes Protocol surface over an ndarray buffer.

    A 1×1 double or logical may live as a Python float or bool in ``_scalar``
    until something asks for the buffer. Materialising clears ``_scalar``, so
    the ndarray is the only source of truth after that (a later write into the
    buffer cannot drift from the scalar).
    """

    __slots__ = ("_buf", "_scalar")

    def __init__(self, data: np.ndarray) -> None:
        if not isinstance(data, np.ndarray):
            raise TypeError("NDArrayValue requires numpy.ndarray")
        # MATLAB drops trailing singleton dims beyond the 2nd (size(zeros(2,3,1))=[2 3]).
        if data.ndim > 2 and data.shape[-1] == 1:
            shape = list(data.shape)
            while len(shape) > 2 and shape[-1] == 1:
                shape.pop()
            data = data.reshape(shape)
        self._buf = data
        self._scalar = None

    @classmethod
    def from_f64(cls, value: float) -> "NDArrayValue":
        self = object.__new__(cls)
        self._buf = None
        # Keep a Python float so 1×1 doubles stay on the _scalar path.
        self._scalar = value if type(value) is float else float(value)
        return self

    @classmethod
    def from_logical(cls, value: bool) -> "NDArrayValue":
        self = object.__new__(cls)
        self._buf = None
        self._scalar = bool(value)
        return self

    def _materialize(self) -> Any:
        buf = self._buf
        if buf is not None:
            return buf
        scalar = self._scalar
        if scalar is None:
            return None
        if type(scalar) is bool:
            buf = np.array([[scalar]], dtype=np.bool_)
        else:
            buf = np.empty((1, 1), dtype=np.float64)
            buf[0, 0] = scalar
        self._buf = buf
        self._scalar = None
        return buf

    @property
    def _data(self):
        return self._materialize()

    @_data.setter
    def _data(self, data) -> None:
        self._buf = data
        self._scalar = None

    def matlab_class(self) -> str:
        scalar = self._scalar
        if scalar is not None and self._buf is None:
            return "logical" if type(scalar) is bool else "double"
        data = self._buf
        if data.dtype == np.bool_ or np.issubdtype(data.dtype, np.bool_):
            return "logical"
        if np.issubdtype(data.dtype, np.integer):
            from openmatlab.numerics.intclass import class_name

            return class_name(data.dtype) or "double"
        if data.dtype in (np.float32, np.complex64):
            return "single"  # (#461)
        return "double"

    @property
    def shape(self) -> Tuple[int, ...]:
        if self._buf is None and self._scalar is not None:
            return (1, 1)
        return tuple(int(x) for x in self._buf.shape)

    @property
    def ndim(self) -> int:
        if self._buf is None and self._scalar is not None:
            return 2
        return int(self._buf.ndim)

    def numel(self) -> int:
        if self._buf is None:
            return 1 if self._scalar is not None else 0
        return int(self._buf.size)

    def is_scalar(self) -> bool:
        return self.numel() == 1

    def backend_buffer(self) -> np.ndarray:
        return self._data

    def __repr__(self) -> str:
        return f"NDArrayValue(shape={self.shape})"
