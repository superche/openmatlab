"""Sandboxed child: run one .m file in a fresh Session and print one JSON line (M12 C02).

Invoked by :mod:`openmatlab.qa.corpus.runner`; not a user entry point. The script's own
stdout/stderr go to the real streams; the JSON verdict is written to the file named by
``OPENMATLAB_RESULT`` so script output can never corrupt it.
"""

from __future__ import annotations

import json
import os
import sys


def _finite_seconds(value):
    if isinstance(value, bool) or not isinstance(value, float):
        return None
    if value < 0 or value != value or value in (float("inf"), float("-inf")):
        return None
    return value


def _attach_observation(out: dict) -> None:
    """Pre-verdict RUSAGE_SELF and already-loaded NumPy. Never changes status."""
    try:
        import resource

        usage = resource.getrusage(resource.RUSAGE_SELF)
        user = _finite_seconds(usage.ru_utime)
        system = _finite_seconds(usage.ru_stime)
        if user is None or system is None:
            reason, user, system = "cpu-value-rejected", None, None
        else:
            reason = "observed"
    except Exception:
        reason, user, system = "rusage-self-failed", None, None
    out.update(
        cpu_pre_verdict_user_s=user,
        cpu_pre_verdict_system_s=system,
        cpu_pre_verdict_timepoint="pre-verdict-write",
        cpu_pre_verdict_scope="rusage-self-direct-process-all-threads",
        cpu_pre_verdict_reason=reason,
    )
    try:
        mod = sys.modules.get("numpy")
        if mod is None:
            version, path, nreason = None, None, "numpy-not-loaded-in-child"
        else:
            version = getattr(mod, "__version__", None)
            path = getattr(mod, "__file__", None)
            if isinstance(version, str) and version and isinstance(path, str) and path:
                nreason = "observed-child-sys-modules"
            else:
                version, path, nreason = None, None, "value-rejected"
    except Exception:
        version, path, nreason = None, None, "numpy-inspect-failed"
    out.update(
        numpy_child_version=version,
        numpy_child_file=path,
        numpy_child_reason=nreason,
        numpy_child_timepoint="pre-verdict-write",
        numpy_child_scope="child-process-sys-modules",
    )


def _acid_skipped(workspace) -> bool:
    """Read ACID's documented status struct, not its printed messages."""
    from openmatlab.runtime.evaluator import EvalError
    from openmatlab.runtime.struct_value import StructValue
    from openmatlab.runtime.value import Array

    error_id = "OpenMATLAB:corpus:InvalidACIDStatus"
    status = workspace.base.get("status")
    if not isinstance(status, StructValue) or not status.is_scalar():
        raise EvalError("ACID driver did not return a scalar status struct", error_id)
    if not status.has("skip"):
        return False
    skip = status.get("skip")
    if not isinstance(skip, Array) or not skip.is_scalar() or skip.matlab_class() != "logical":
        raise EvalError("ACID status.skip must be a scalar logical", error_id)
    return bool(skip.backend_buffer().item())


def main(argv) -> int:
    path, mode = argv[0], (argv[1] if len(argv) > 1 else "run")
    folder = argv[2] if len(argv) > 2 else os.path.dirname(os.path.abspath(path))
    out = {"status": "pass", "error_id": "", "message": "", "kind": ""}
    try:
        from openmatlab.host.repl import ReplSession
        from openmatlab.lang.lexer import LexerError
        from openmatlab.lang.parser import ParseError
        from openmatlab.runtime.evaluator import EvalError

        p = path.replace("'", "''")
        try:
            r = ReplSession()
            fixture = os.environ.get("OPENMATLAB_INPUT")
            if fixture and os.path.isfile(fixture):
                r.feed_input(open(fixture, encoding="utf-8").read().splitlines())
            r.run_line("addpath('%s');" % folder.replace("'", "''"))
            if mode == "parse":
                from openmatlab.lang.classdef_parser import is_classdef_source, parse_classdef
                from openmatlab.lang.parser import parse

                text = open(path, encoding="utf-8", errors="replace").read()
                (parse_classdef if is_classdef_source(text) else parse)(text)  # classdef files are MATLAB too (#798)
            else:
                r.run_line(f"run('{p}');")
                if mode == "acid-scene" and _acid_skipped(r.workspace):
                    out.update(status="skip", kind="upstream-skip",
                               message="ACID returned status.skip=true")
        except (LexerError, ParseError) as exc:
            out.update(status="error", kind="parse", message=str(exc))
        except EvalError as exc:
            out.update(status="error", kind="eval", message=str(exc), error_id=getattr(exc, "identifier", "") or "")
        except RecursionError as exc:
            out.update(status="error", kind="eval", message=f"Maximum recursion limit reached ({exc})",
                       error_id="MATLAB:recursionLimit")
    except SystemExit as exc:  # exit/quit inside a script
        if mode == "acid-scene" and not exc.code:
            out.update(status="error", kind="eval", error_id="OpenMATLAB:corpus:InvalidACIDStatus",
                       message="ACID exited before returning its status")
        else:
            out.update(status="pass" if not exc.code else "error", kind="exit", message=f"exit({exc.code})")
    except BaseException as exc:  # internal crash: report, never a traceback on the user's terminal
        out.update(status="crash", kind="internal", message=f"{type(exc).__name__}: {exc}")
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    res = os.environ.get("OPENMATLAB_RESULT")
    if res:
        _attach_observation(out)
        with open(res, "w", encoding="utf-8") as fh:
            json.dump(out, fh)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
