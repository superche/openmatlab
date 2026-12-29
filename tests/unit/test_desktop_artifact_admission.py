"""Independent artifact checks for M24 (#1081); no release or signing action."""
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest

pytestmark = pytest.mark.unit
SCRIPT = Path(__file__).resolve().parents[2] / "packaging/verify_desktop_artifact.py"
WINDOWS = "OpenMATLAB-0.0.2-windows-x64-setup-unsigned.exe"
MACOS = "OpenMATLAB-0.0.2-macos-arm64.dmg"


def pair(directory, name, newline="\n"):
    data = b"test installer bytes; not a runnable or signed application"
    (directory / name).write_bytes(data)
    (directory / (name + ".sha256")).write_bytes(
        (hashlib.sha256(data).hexdigest() + "  " + name + newline).encode("ascii")
    )


def invoke(directory, platform, version="0.0.2"):
    return subprocess.run([sys.executable, str(SCRIPT), str(directory),
                           "--version", version, "--platform", platform],
                          capture_output=True, text=True)


@pytest.mark.parametrize("platform,name,newline", [
    ("windows-x64", WINDOWS, "\r\n"), ("macos-arm64", MACOS, "\n"),
])
def test_each_track_has_independent_artifact_identity(tmp_path, platform, name, newline):
    pair(tmp_path, name, newline)
    result = invoke(tmp_path, platform)
    assert result.returncode == 0, result.stderr
    assert name in result.stdout


@pytest.mark.parametrize("name,platform", [
    ("OpenMATLAB-0.0.2-windows-x64-setup.exe", "windows-x64"),
    ("OpenMATLAB-0.0.2-macos-arm64-unsigned.dmg", "macos-arm64"),
    ("OpenMATLAB-0.0.1-windows-x64-setup-unsigned.exe", "windows-x64"),
])
def test_wrong_track_label_or_version_is_rejected(tmp_path, name, platform):
    pair(tmp_path, name)
    result = invoke(tmp_path, platform)
    assert result.returncode == 1
    assert "expected exactly" in result.stderr


@pytest.mark.parametrize("fault", ["tamper", "missing", "extra", "redirect", "empty"])
def test_invalid_artifact_is_rejected(tmp_path, fault):
    pair(tmp_path, WINDOWS)
    checksum = tmp_path / (WINDOWS + ".sha256")
    if fault == "tamper":
        (tmp_path / WINDOWS).write_bytes(b"modified")
    elif fault == "missing":
        checksum.unlink()
    elif fault == "extra":
        (tmp_path / "other.exe").write_bytes(b"unexpected")
    elif fault == "redirect":
        checksum.write_text(checksum.read_text().replace(WINDOWS, "../" + WINDOWS))
    else:
        (tmp_path / WINDOWS).write_bytes(b"")
        checksum.write_text(hashlib.sha256(b"").hexdigest() + "  " + WINDOWS + "\n")
    result = invoke(tmp_path, "windows-x64")
    assert result.returncode == 1
    assert "artifact rejected" in result.stderr
