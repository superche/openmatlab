#!/usr/bin/env python3
"""Run Option B: manifest YAML + ToolboxPath-like load path."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))

from host import load_path  # noqa: E402


def main() -> None:
    roots = [HERE / "toolboxes"]
    commands, panels, ux = load_path(roots)
    print("=== Option B: manifest YAML + load path ===")
    print("path:", [str(r) for r in roots])
    print("commands:", sorted(commands))
    print("bode(G):", commands["bode"]("G"))
    G = commands["tf"]([1], [1, 1])
    print("tf([1],[1 1]) class:", G.matlab_class())
    print("tf is string:", isinstance(G, str))
    t = np.linspace(0.0, 5.0, 51)
    y = commands["step"](G, t)
    exact = 1.0 - np.exp(-t)
    err = float(np.max(np.abs(y - exact)))
    print("step samples:", int(y.size), "y(0)=", float(y[0]), "y(end)=", float(y[-1]))
    print("step max abs err vs 1-exp(-t):", err)
    T = commands["feedback"](G, 1)
    yt = commands["step"](T, t)
    exact_t = 0.5 * (1.0 - np.exp(-2.0 * t))
    err_t = float(np.max(np.abs(yt - exact_t)))
    print("feedback(G,1) class:", T.matlab_class())
    print("feedback step max abs err vs 0.5*(1-exp(-2t)):", err_t)
    print("panels:", panels)
    print("ux:", ux)
    print("OK")


if __name__ == "__main__":
    main()
