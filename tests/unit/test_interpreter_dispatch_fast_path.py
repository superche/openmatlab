"""Semantic equivalence for interpreter dispatch, lookup, and scalar fast paths.

New file only: existing locked assertions stay untouched. Each case checks a
language boundary that the faster paths must keep identical.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np
import pytest

from openmatlab.host.display import NullDisplay
from openmatlab.host.repl import ReplSession
from openmatlab.runtime.session import Session

pytestmark = [pytest.mark.unit, pytest.mark.needs_numpy]


def _session():
    session = Session.create_default()
    session.display = NullDisplay()
    return session, ReplSession(session)


def _run(src: str, session=None, repl=None):
    if session is None:
        session, repl = _session()
    repl.run_line(src)
    return session.workspace


def _buf(ws, name: str) -> np.ndarray:
    return np.asarray(ws.get(name).backend_buffer())


def _f64(ws, name: str) -> np.ndarray:
    return np.asarray(ws.get(name).backend_buffer(), dtype=np.float64)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --- _find_private: cache invalidation, same-second writes, shadowing ----------


def test_private_mtime_change_invalidates_listing(tmp_path):
    priv = tmp_path / "private"
    _write(priv / "sq.m", "function r = sq(x)\nr = x + 1;\nend\n")
    _write(tmp_path / "pub.m", "function r = pub(x)\nr = sq(x);\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); a = pub(3);")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 4.0

    _write(priv / "cube.m", "function r = cube(x)\nr = x * 3;\nend\n")
    _write(tmp_path / "pub3.m", "function r = pub3(x)\nr = cube(x);\nend\n")
    os.utime(priv, None)
    repl.run_line("b = pub3(3);")
    assert _f64(session.workspace, "b").reshape(-1)[0] == 9.0


def test_private_same_second_write_is_visible_when_dir_mtime_is_restored(tmp_path):
    priv = tmp_path / "private"
    _write(priv / "one.m", "function r = one()\nr = 1;\nend\n")
    _write(tmp_path / "pub.m", "function r = pub()\nr = one();\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); a = pub();")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 1.0

    stamp = priv.stat()
    _write(priv / "two.m", "function r = two()\nr = 2;\nend\n")
    os.utime(priv, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    _write(tmp_path / "pub2.m", "function r = pub2()\nr = two();\nend\n")
    repl.run_line("b = pub2();")
    assert _f64(session.workspace, "b").reshape(-1)[0] == 2.0


def test_private_shadows_builtin_and_stays_hidden_outside(tmp_path):
    priv = tmp_path / "private"
    _write(priv / "abs.m", "function r = abs(x)\nr = 99;\nend\n")
    _write(tmp_path / "pub.m", "function r = pub()\nr = abs(-3);\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); a = pub(); b = abs(-3);")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 99.0
    assert _f64(session.workspace, "b").reshape(-1)[0] == 3.0


def test_private_runtime_create_delete_and_rename(tmp_path):
    _write(tmp_path / "caller.m", "function r = caller()\nr = late();\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}');")
    repl.run_line("try, missing = caller(); ok = 0; catch, ok = 1; end")
    assert _f64(session.workspace, "ok").reshape(-1)[0] == 1.0

    priv = tmp_path / "private"
    priv.mkdir()
    _write(priv / "late.m", "function r = late()\nr = 7;\nend\n")
    repl.run_line("a = caller();")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 7.0

    (priv / "late.m").rename(priv / "later.m")
    repl.run_line("try, b = caller(); gone = 0; catch, gone = 1; end")
    assert _f64(session.workspace, "gone").reshape(-1)[0] == 1.0

    (priv / "later.m").rename(priv / "late.m")
    repl.run_line("c = caller();")
    assert _f64(session.workspace, "c").reshape(-1)[0] == 7.0

    (priv / "late.m").unlink()
    repl.run_line("try, d = caller(); gone2 = 0; catch, gone2 = 1; end")
    assert _f64(session.workspace, "gone2").reshape(-1)[0] == 1.0


def test_private_relative_and_cross_directory_lookup(tmp_path, monkeypatch):
    left = tmp_path / "left"
    right = tmp_path / "right"
    _write(left / "private" / "whoami.m", "function r = whoami()\nr = 1;\nend\n")
    _write(right / "private" / "whoami.m", "function r = whoami()\nr = 2;\nend\n")
    _write(left / "fromleft.m", "function r = fromleft()\nr = whoami();\nend\n")
    _write(right / "fromright.m", "function r = fromright()\nr = whoami();\nend\n")
    session, repl = _session()
    monkeypatch.chdir(tmp_path)
    repl.run_line("addpath('left'); addpath('right'); a = fromleft(); b = fromright();")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 1.0
    assert _f64(session.workspace, "b").reshape(-1)[0] == 2.0


def test_path_lookup_sees_same_second_write_after_mtime_restore(tmp_path):
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}');")
    repl.run_line("try, missing = latepath(); gone = 0; catch, gone = 1; end")
    assert _f64(session.workspace, "gone").reshape(-1)[0] == 1.0

    stamp = tmp_path.stat()
    _write(tmp_path / "latepath.m", "function r = latepath()\nr = 11;\nend\n")
    os.utime(tmp_path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    repl.run_line("a = latepath();")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 11.0


def test_path_lookup_runtime_create_and_delete(tmp_path):
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}');")
    _write(tmp_path / "fresh.m", "function r = fresh()\nr = 4;\nend\n")
    repl.run_line("a = fresh();")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 4.0
    (tmp_path / "fresh.m").unlink()
    repl.run_line("try, b = fresh(); gone = 0; catch, gone = 1; end")
    assert _f64(session.workspace, "gone").reshape(-1)[0] == 1.0


def test_caller_already_inside_private_sees_sibling_private_files(tmp_path):
    priv = tmp_path / "private"
    _write(priv / "helper.m", "function r = helper()\nr = 5;\nend\n")
    _write(priv / "top.m", "function r = top()\nr = helper();\nend\n")
    _write(tmp_path / "pub.m", "function r = pub()\nr = top();\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); a = pub();")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 5.0


# --- classdef / subsref short-circuit -----------------------------------------


_REG = """classdef Reg
  properties
    hits = 0
    v = 0
  end
  methods
    function obj = Reg(v)
      if nargin, obj.v = v; end
    end
    function varargout = subsref(obj, s)
      if strcmp(s(1).type, '()')
        obj.hits = obj.hits + 1;
        varargout{1} = obj.v + s(1).subs{1};
      else
        varargout{1} = builtin('subsref', obj, s);
      end
    end
  end
end
"""

_CHILD = """classdef Child < Reg
  methods
    function obj = Child(v)
      obj = obj@Reg(v);
    end
  end
end
"""


def test_numeric_paren_index_is_not_captured_by_subsref(tmp_path):
    (tmp_path / "Reg.m").write_text(_REG, encoding="utf-8")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); a = [10 20 30]; b = a(2); c = a(1,3);")
    assert _f64(session.workspace, "b").reshape(-1)[0] == 20.0
    assert _f64(session.workspace, "c").reshape(-1)[0] == 30.0


def test_classdef_subsref_and_subclass_still_dispatch(tmp_path):
    (tmp_path / "Reg.m").write_text(_REG, encoding="utf-8")
    (tmp_path / "Child.m").write_text(_CHILD, encoding="utf-8")
    session, repl = _session()
    repl.run_line(
        f"addpath('{tmp_path.as_posix()}'); "
        "r = Reg(4); x = r(3); "
        "k = Child(5); y = k(2);"
    )
    assert _f64(session.workspace, "x").reshape(-1)[0] == 7.0
    assert _f64(session.workspace, "y").reshape(-1)[0] == 7.0


def test_function_handle_cell_and_struct_indexing_keep_original_dispatch():
    ws = _run(
        "f = @sin; y = f(0); "
        "c = {10, 20, 30}; cv = c{2}; cs = c(2); "
        "s.a = 8; s.b = 9; sv = s.a; "
        "t = [1 2; 3 4]; tv = t(2,1);"
    )
    assert _f64(ws, "y").reshape(-1)[0] == 0.0
    assert _f64(ws, "cv").reshape(-1)[0] == 20.0
    assert ws.get("cs").get(0, 0).backend_buffer().reshape(-1)[0] == 20.0
    assert _f64(ws, "sv").reshape(-1)[0] == 8.0
    assert _f64(ws, "tv").reshape(-1)[0] == 3.0


def test_chebfun_like_classdef_subsref_is_not_short_circuited(tmp_path):
    src = """classdef chebfun
  properties
    c = 0
  end
  methods
    function obj = chebfun(c)
      if nargin, obj.c = c; end
    end
    function varargout = subsref(obj, s)
      varargout{1} = obj.c + 1;
    end
  end
end
"""
    pref = """classdef chebfunpref
  methods
    function varargout = subsref(obj, s)
      varargout{1} = 42;
    end
  end
end
"""
    (tmp_path / "chebfun.m").write_text(src, encoding="utf-8")
    (tmp_path / "chebfunpref.m").write_text(pref, encoding="utf-8")
    session, repl = _session()
    repl.run_line(
        f"addpath('{tmp_path.as_posix()}'); "
        "f = chebfun(3); a = f(1); p = chebfunpref(); b = p(1);"
    )
    assert _f64(session.workspace, "a").reshape(-1)[0] == 4.0
    assert _f64(session.workspace, "b").reshape(-1)[0] == 42.0


# --- nested scopes, eval, assignin, clear, dynamic shadowing -------------------


def test_nested_function_reads_and_writes_outer_variable(tmp_path):
    src = (
        "function y = outer(x)\n"
        "  a = 10;\n"
        "  bump(x);\n"
        "  y = a;\n"
        "  function bump(k)\n"
        "    a = a + k;\n"
        "  end\n"
        "end\n"
    )
    (tmp_path / "outer.m").write_text(src, encoding="utf-8")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); r = outer(5);")
    assert _f64(session.workspace, "r").reshape(-1)[0] == 15.0


def test_eval_assignin_clear_and_variable_shadowing_function(tmp_path):
    _write(tmp_path / "twice.m", "function r = twice(x)\nr = x * 2;\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}');")
    repl.run_line("eval('shadow = 3;'); a = shadow;")
    assert _f64(session.workspace, "a").reshape(-1)[0] == 3.0

    repl.run_line("assignin('base', 'planted', 11); b = planted;")
    assert _f64(session.workspace, "b").reshape(-1)[0] == 11.0

    repl.run_line("twice = 9; c = twice; clear twice; d = twice(4);")
    assert _f64(session.workspace, "c").reshape(-1)[0] == 9.0
    assert _f64(session.workspace, "d").reshape(-1)[0] == 8.0


def test_unbound_name_still_calls_zero_arg_function(tmp_path):
    _write(tmp_path / "answer.m", "function r = answer()\nr = 42;\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); r = answer;")
    assert _f64(session.workspace, "r").reshape(-1)[0] == 42.0


def test_nested_workspace_lookup_walks_outer_frames(tmp_path):
    src = (
        "function y = nestget()\n"
        "  outer = 4;\n"
        "  y = inner();\n"
        "  function z = inner()\n"
        "    local = 1;\n"
        "    z = outer + local;\n"
        "  end\n"
        "end\n"
    )
    (tmp_path / "nestget.m").write_text(src, encoding="utf-8")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); r = nestget();")
    assert _f64(session.workspace, "r").reshape(-1)[0] == 5.0


# --- numeric and type boundaries ---------------------------------------------


def test_complex_from_real_power_and_negative_base():
    ws = _run("a = (-1)^0.5; b = (-8)^(1/3); c = (-2)^2; d = 2^10;")
    a = _buf(ws, "a").reshape(-1)[0]
    b = _buf(ws, "b").reshape(-1)[0]
    assert np.iscomplexobj(a) and abs(a.imag) > 0
    assert np.iscomplexobj(b) and abs(b.imag) > 0
    assert _f64(ws, "c").reshape(-1)[0] == 4.0
    assert _f64(ws, "d").reshape(-1)[0] == 1024.0


def test_nan_inf_and_signed_zero():
    ws = _run(
        "n = NaN; p = Inf; m = -Inf; z = -0; "
        "nn = n + 1; pp = p + 1; mm = m + 1; "
        "sz = -z; mz = max(-0, 0); "
        "tn = isnan(n); tp = isinf(p); tm = isinf(m);"
    )
    assert np.isnan(_f64(ws, "n").reshape(-1)[0])
    assert np.isposinf(_f64(ws, "p").reshape(-1)[0])
    assert np.isneginf(_f64(ws, "m").reshape(-1)[0])
    z = _f64(ws, "z").reshape(-1)[0]
    assert z == 0.0 and np.signbit(z)
    assert np.isnan(_f64(ws, "nn").reshape(-1)[0])
    assert np.isposinf(_f64(ws, "pp").reshape(-1)[0])
    assert np.isneginf(_f64(ws, "mm").reshape(-1)[0])
    sz = _f64(ws, "sz").reshape(-1)[0]
    assert sz == 0.0 and not np.signbit(sz)
    mz = _f64(ws, "mz").reshape(-1)[0]
    assert mz == 0.0 and np.signbit(mz)
    assert bool(_buf(ws, "tn")) and bool(_buf(ws, "tp")) and bool(_buf(ws, "tm"))


def test_integer_saturation_and_promotion():
    ws = _run(
        "a = int8(127) + int8(1); "
        "b = uint8(0) - uint8(1); "
        "c = int8(3) + 1; "
        "d = uint8(250) + 10;"
    )
    assert ws.get("a").matlab_class() == "int8"
    assert int(_buf(ws, "a").reshape(-1)[0]) == 127
    assert ws.get("b").matlab_class() == "uint8"
    assert int(_buf(ws, "b").reshape(-1)[0]) == 0
    assert int(_buf(ws, "d").reshape(-1)[0]) == 255
    # int8 + double promotes; the fast scalar path must not steal this case.
    assert ws.get("c").matlab_class() in ("int8", "double")
    assert float(np.asarray(_buf(ws, "c")).reshape(-1)[0]) == 4.0


def test_logical_index_and_arithmetic():
    ws = _run(
        "v = [10 20 30 40]; m = [true false true false]; "
        "picked = v(m); "
        "s = true + true; "
        "both = true & false; either = true | false; "
        "ix = v([true true false false]);"
    )
    assert np.array_equal(_f64(ws, "picked").reshape(-1), np.array([10.0, 30.0]))
    assert _f64(ws, "s").reshape(-1)[0] == 2.0
    assert not bool(_buf(ws, "both")) and bool(_buf(ws, "either"))
    assert np.array_equal(_f64(ws, "ix").reshape(-1), np.array([10.0, 20.0]))


def test_empty_arrays_and_scalar_broadcast_boundaries():
    ws = _run(
        "e = []; "
        "s = 1 + 2; "
        "row = [1 2 3] + 1; "
        "col = [1; 2; 3] + 1; "
        "one = [7] + 1; "
        "bad = 0; "
        "try, bad = [1 2] + [1 2 3]; ok = 0; catch, ok = 1; end"
    )
    assert _buf(ws, "e").size == 0
    assert _f64(ws, "s").shape == (1, 1) and _f64(ws, "s").reshape(-1)[0] == 3.0
    assert np.array_equal(_f64(ws, "row").reshape(-1), np.array([2.0, 3.0, 4.0]))
    assert np.array_equal(_f64(ws, "col").reshape(-1), np.array([2.0, 3.0, 4.0]))
    assert _f64(ws, "one").reshape(-1)[0] == 8.0
    assert _f64(ws, "ok").reshape(-1)[0] == 1.0


def test_scalar_index_keeps_logical_and_double_classes():
    ws = _run("d = 3.5; ld = d(1); m = true; lm = m(1); v = [false true]; lv = v(2);")
    assert ws.get("ld").matlab_class() == "double"
    assert _f64(ws, "ld").reshape(-1)[0] == 3.5
    assert ws.get("lm").matlab_class() == "logical" and bool(_buf(ws, "lm"))
    assert ws.get("lv").matlab_class() == "logical" and bool(_buf(ws, "lv"))


def test_mfile_too_many_inputs_and_missing_outputs_keep_errors(tmp_path):
    _write(tmp_path / "need.m", "function y = need(x)\ny = x;\nend\n")
    _write(tmp_path / "noout.m", "function y = noout()\nz = 1;\nend\n")
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}');")
    repl.run_line("try, a = need(1, 2); ea = 0; catch, ea = 1; end")
    repl.run_line("try, b = noout(); eb = 0; catch, eb = 1; end")
    assert _f64(session.workspace, "ea").reshape(-1)[0] == 1.0
    assert _f64(session.workspace, "eb").reshape(-1)[0] == 1.0


def test_zero_base_negative_exponent_returns_signed_inf():
    ws = _run("a = 0^-1; b = 0.^(-1); c = (-0)^(-1); d = 0^(-0.5);")
    a = _f64(ws, "a").reshape(-1)[0]
    b = _f64(ws, "b").reshape(-1)[0]
    c = _f64(ws, "c").reshape(-1)[0]
    d = _f64(ws, "d").reshape(-1)[0]
    assert np.isposinf(a) and not np.signbit(a) and math.copysign(1.0, a) > 0
    assert np.isposinf(b) and not np.signbit(b) and (1.0 / b) == 0.0
    assert np.isneginf(c) and np.signbit(c) and math.copysign(1.0, 1.0 / c) < 0
    assert np.isposinf(d) and not np.signbit(d) and math.copysign(1.0, d) > 0


def test_path_lookup_sees_writers_inside_one_script(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "drv.m").write_text(
        "\n".join(
            [
                "try, z = latepath(); miss = 0; catch, miss = 1; end",
                "fid = fopen('latepath.m', 'w');",
                "fprintf(fid, 'function r = latepath()\\nr = 11;\\nend\\n');",
                "fclose(fid);",
                "a = latepath();",
                "fid2 = fopen('fwfn.m', 'w');",
                "fwrite(fid2, 1);",
                "fclose(fid2);",
                "ef = exist('fwfn', 'file');",
                "dlmwrite('dlmfn.m', 1);",
                "ed = exist('dlmfn', 'file');",
                "writematrix(1, 'wmfn.m');",
                "ew = exist('wmfn', 'file');",
                "delete('latepath.m');",
                "try, b = latepath(); gone = 0; catch, gone = 1; end",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); drv;")
    assert _f64(session.workspace, "miss").reshape(-1)[0] == 1.0
    assert _f64(session.workspace, "a").reshape(-1)[0] == 11.0
    assert _f64(session.workspace, "ef").reshape(-1)[0] == 2.0
    assert _f64(session.workspace, "ed").reshape(-1)[0] == 2.0
    assert _f64(session.workspace, "ew").reshape(-1)[0] == 2.0
    assert _f64(session.workspace, "gone").reshape(-1)[0] == 1.0


def test_private_lookup_sees_writers_inside_one_script(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "caller.m").write_text("function r = caller()\nr = late();\nend\n", encoding="utf-8")
    (tmp_path / "drv.m").write_text(
        "\n".join(
            [
                "try, z = caller(); miss = 0; catch, miss = 1; end",
                "mkdir('private');",
                "fid = fopen(fullfile('private', 'late.m'), 'w');",
                "fprintf(fid, 'function r = late()\\nr = 7;\\nend\\n');",
                "fclose(fid);",
                "a = caller();",
                "delete(fullfile('private', 'late.m'));",
                "try, b = caller(); gone = 0; catch, gone = 1; end",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    session, repl = _session()
    repl.run_line(f"addpath('{tmp_path.as_posix()}'); drv;")
    assert _f64(session.workspace, "miss").reshape(-1)[0] == 1.0
    assert _f64(session.workspace, "a").reshape(-1)[0] == 7.0
    assert _f64(session.workspace, "gone").reshape(-1)[0] == 1.0
