"""macOS corpus runner: seed each sandbox with a private Matplotlib font-cache copy.

References #1083. Linux CI exercises the darwin path by monkeypatching
``sys.platform`` and stubbing the warmup so the suite does not rebuild fonts.
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

from openmatlab.qa.corpus import runner

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _reset_font_cache_state():
    runner._MACOS_FONT_CACHE_DIR = None
    runner._MACOS_FONT_CACHE_READY = False
    yield
    runner._MACOS_FONT_CACHE_DIR = None
    runner._MACOS_FONT_CACHE_READY = False


def _write_cache(directory: Path, *, extra=True) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    fontlist = directory / "fontlist-v3.11.0.json"
    fontlist.write_text('{"_version": 3110, "list": []}\n', encoding="utf-8")
    if extra:
        (directory / "matplotlibrc").write_text("backend: Agg\n", encoding="utf-8")
        (directory / "tex.cache").write_text("nope\n", encoding="utf-8")
    return fontlist


def test_non_darwin_seed_is_a_noop(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "linux")
    called = {"n": 0}

    def boom():
        called["n"] += 1
        raise AssertionError("warmup must stay off the Linux path")

    monkeypatch.setattr(runner, "_macos_font_cache_dir", boom)
    home = tmp_path / "sandbox"
    home.mkdir()
    runner._seed_macos_font_cache(home)
    assert called["n"] == 0
    assert not (home / ".matplotlib").exists()


def test_darwin_seed_copies_only_font_cache_files(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    cache = tmp_path / "warm"
    fontlist = _write_cache(cache)
    monkeypatch.setattr(runner, "_macos_font_cache_dir", lambda: cache)
    home = tmp_path / "sandbox"
    home.mkdir()
    runner._seed_macos_font_cache(home)
    dest = home / ".matplotlib"
    assert (dest / fontlist.name).read_text(encoding="utf-8") == fontlist.read_text(encoding="utf-8")
    assert not (dest / "matplotlibrc").exists()
    assert not (dest / "tex.cache").exists()
    copied = dest / fontlist.name
    copied.write_text("mutated\n", encoding="utf-8")
    assert fontlist.read_text(encoding="utf-8") != "mutated\n"


def test_each_sandbox_gets_an_independent_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    cache = tmp_path / "warm"
    _write_cache(cache, extra=False)
    monkeypatch.setattr(runner, "_macos_font_cache_dir", lambda: cache)
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    runner._seed_macos_font_cache(a)
    runner._seed_macos_font_cache(b)
    fa = a / ".matplotlib" / "fontlist-v3.11.0.json"
    fb = b / ".matplotlib" / "fontlist-v3.11.0.json"
    assert fa.is_file() and fb.is_file()
    assert fa.resolve() != fb.resolve()
    fa.write_text("only-a\n", encoding="utf-8")
    assert fb.read_text(encoding="utf-8") != "only-a\n"


def test_warmup_runs_once_under_concurrent_callers(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    cache = tmp_path / "warm"
    _write_cache(cache, extra=False)
    started = threading.Barrier(4)
    calls = {"n": 0}
    lock = threading.Lock()

    def slow_warmup():
        with lock:
            calls["n"] += 1
        time.sleep(0.05)
        return cache

    monkeypatch.setattr(runner, "_warmup_macos_font_cache", slow_warmup)

    def worker():
        started.wait()
        runner._macos_font_cache_dir()

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert calls["n"] == 1
    assert runner._MACOS_FONT_CACHE_DIR == cache


def test_warmup_failure_falls_back_without_raising(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")

    def boom():
        raise RuntimeError("warmup failed")

    monkeypatch.setattr(runner, "_warmup_macos_font_cache", boom)
    home = tmp_path / "sandbox"
    home.mkdir()
    runner._seed_macos_font_cache(home)
    assert not (home / ".matplotlib").exists()
    assert runner._macos_font_cache_dir() is None


def test_copy_failure_falls_back_without_raising(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    cache = tmp_path / "warm"
    _write_cache(cache, extra=False)
    monkeypatch.setattr(runner, "_macos_font_cache_dir", lambda: cache)

    def boom(*_a, **_k):
        raise OSError("copy failed")

    monkeypatch.setattr(runner.shutil, "copy2", boom)
    home = tmp_path / "sandbox"
    home.mkdir()
    runner._seed_macos_font_cache(home)


def test_seed_failure_does_not_hide_child_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    monkeypatch.setattr(runner, "_macos_font_cache_dir", lambda: (_ for _ in ()).throw(RuntimeError("no cache")))
    script = tmp_path / "e.m"
    script.write_text("error('a:b','boom');\n", encoding="utf-8")
    result = runner.run_one(script, timeout=20)
    assert (result.status, result.error_id) == ("error", "a:b")


@pytest.mark.skipif(sys.platform != "darwin", reason="real macOS font-cache warmup")
def test_darwin_disp_finishes_inside_three_seconds(tmp_path):
    script = tmp_path / "ok.m"
    script.write_text("disp(7)\n", encoding="utf-8")
    result = runner.run_one(script, timeout=3)
    assert result.status == "pass"
    assert result.stdout.strip() == "7"
    assert result.elapsed < 3
