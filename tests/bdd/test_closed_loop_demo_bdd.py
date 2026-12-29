"""M23 closed-loop demo, exercised through the command-line entry point."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

import numpy as np
import pytest
from pytest_bdd import scenarios, then, when

from openmatlab.qa.paths import repo_root

pytest.importorskip("matplotlib")
pytestmark = [pytest.mark.unit, pytest.mark.bdd, pytest.mark.needs_numpy, pytest.mark.needs_matplotlib]
scenarios("../../features/closed_loop_demo.feature")


@when("I run the closed-loop mass-spring-damper demo")
def run_demo(tmp_path):
    script = tmp_path / "mass_spring_damper.m"
    shutil.copyfile(repo_root() / "demos/closed-loop/mass_spring_damper.m", script)
    result = subprocess.run(
        [sys.executable, "-m", "openmatlab.host.cli", "-e", f"run('{script.as_posix()}');"],
        cwd=tmp_path, env={**os.environ, "MPLBACKEND": "Agg"},
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "M23 m=1 maxerr=" in result.stdout and "M23 m=4 maxerr=" in result.stdout


@then("both exported responses satisfy the independent closed-loop reference")
def check_response(tmp_path):
    values = np.loadtxt(tmp_path / "out/response.csv", delimiter=",")
    assert values.shape == (301, 3)
    t = np.arange(301) / 10
    wd = np.sqrt(3) / 2
    ref1 = 0.75 * (1 - np.exp(-2*t) * (1 + 2*t))
    ref2 = 0.75 * (1 - np.exp(-t/2) * (np.cos(wd*t) + np.sin(wd*t)/np.sqrt(3)))
    np.testing.assert_allclose(values[:, 0], t, rtol=0, atol=1e-12)
    np.testing.assert_allclose(values[:, 1], ref1, rtol=0, atol=1e-8)
    np.testing.assert_allclose(values[:, 2], ref2, rtol=0, atol=1e-8)


@then("the computed response chart is exported")
def check_chart(tmp_path):
    import matplotlib.image as mpimg

    img = mpimg.imread(tmp_path / "out/response.png")
    assert img.shape[0] > 100 and img.shape[1] > 100
    assert float(img.std()) > 0.01
