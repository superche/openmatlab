"""Toolbox / MATLAB-like search path."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import stat as _stat
from typing import Dict, FrozenSet, List, Optional, Sequence, Tuple

_LISTINGS: Dict[str, Tuple[int, int, FrozenSet[str]]] = {}

# Lookup generation. A repeated find_mfile of the same name skips posix.stat
# while this stays put; addpath/rmpath, eval/program boundaries and filesystem
# mutations bump it so a same-second write cannot hide behind a coarse mtime.
_PATH_GEN = 0


def note_path_fs_change() -> None:
    """Drop the find_mfile skip-stat path after the search tree may have changed."""
    global _PATH_GEN
    _PATH_GEN += 1


def _listing(d: str) -> Optional[FrozenSet[str]]:
    """Names in directory ``d`` (None if not a directory), cached on mtime and lookup generation."""
    try:
        st = os.stat(d)
    except OSError:
        return None
    if not _stat.S_ISDIR(st.st_mode):
        return None
    hit = _LISTINGS.get(d)
    gen = _PATH_GEN
    if hit is not None and hit[0] == st.st_mtime_ns and hit[1] == gen:
        return hit[2]
    try:
        names = frozenset(os.listdir(d))
    except OSError:
        return None
    # Same-second writes bump the generation, so a matching mtime is not enough.
    _LISTINGS[d] = (st.st_mtime_ns, gen, names)
    return names


@dataclass
class ToolboxPath:
    """Ordered search path for user/toolbox function files."""

    entries: List[Path] = field(default_factory=list)

    def addpath(self, *paths: str | Path, append: bool = False) -> None:
        resolved = [Path(p).expanduser().resolve() for p in paths]
        if append:
            self.entries.extend(resolved)
        else:
            self.entries[0:0] = resolved
        note_path_fs_change()

    def rmpath(self, *paths: str | Path) -> None:
        remove = {Path(p).expanduser().resolve() for p in paths}
        self.entries = [e for e in self.entries if e not in remove]
        note_path_fs_change()

    def list(self) -> Sequence[Path]:
        return tuple(self.entries)

    def find_mfile(self, name: str) -> Path | None:
        """Locate name.m (or name.M) on the path; first match wins."""
        # A repeated lookup of the same name is the same file while the directories
        # that could shadow it keep their mtimes (a new or removed file changes that).
        state = self.__dict__.setdefault("_find_state", {})
        tops = tuple(str(e) for e in self.entries)
        if state.get("tops") != tops:
            state["tops"] = tops
            state["hits"] = {}
        hits = state["hits"]
        gen = _PATH_GEN
        slot = hits.get(name)
        # Same generation: reuse the hit only while the watched directory mtimes stay put.
        if slot is not None and slot[0] == gen:
            try:
                if all(os.stat(d).st_mtime_ns == mt for d, mt in slot[1]):
                    return slot[2]
            except OSError:
                pass
        # Generation changed, or a watched mtime moved: always re-search. A
        # same-second write can leave directory stamps looking unchanged, so a
        # generation bump still forces a fresh search.
        found, watched = self._search_mfile(name)
        if watched is not None:
            hits[name] = (gen, watched, found)
        else:
            hits.pop(name, None)
        return found

    def _search_mfile(self, name: str):
        """Return (resolved path or None, directories whose mtime guards that answer)."""
        base = Path(name).name
        if base.lower().endswith(".m"):
            base = base[:-2]
        parts = base.split(".")  # pkg.sub.name -> +pkg/+sub/name.m (M8 O-E5)
        if any(not p for p in parts):
            return None, None
        sub = Path(*["+" + p for p in parts[:-1]]) if len(parts) > 1 else Path()
        base = parts[-1]
        candidates = (f"{base}.m", f"{base}.M")
        watched = []
        for entry in self.entries:
            entry_s = str(entry)
            try:
                watched.append((entry_s, os.stat(entry_s).st_mtime_ns))
            except OSError:
                watched.append((entry_s, None))
            top = _listing(entry_s)
            if top is None:
                continue
            d = entry / sub if parts[:-1] else entry
            if parts[:-1]:
                d_s = str(d)
                try:
                    watched.append((d_s, os.stat(d_s).st_mtime_ns))
                except OSError:
                    watched.append((d_s, None))
            names = _listing(str(d)) if parts[:-1] else top
            cls = None
            for cand in candidates:
                if names is not None and cand in names:
                    hit = d / cand
                    if hit.is_file():
                        return hit.resolve(), self._watch(watched, hit.parent)
                if names is not None and ("@" + base) in names:
                    if cls is None:
                        cls = _listing(str(d / ("@" + base))) or frozenset()
                    if cand in cls:
                        hit = d / ("@" + base) / cand  # class folder (#766)
                        if hit.is_file():
                            return hit.resolve(), self._watch(watched, hit.parent)
        return None, tuple(watched)

    @staticmethod
    def _watch(watched, parent: Path):
        """Mtimes that must stay put for a cached hit: path entries already seen, plus the file's folder."""
        parent_s = str(parent)
        out = list(watched)
        if all(d != parent_s for d, _ in out):
            try:
                out.append((parent_s, os.stat(parent_s).st_mtime_ns))
            except OSError:
                return None
        if any(mt is None for _, mt in out):
            return None
        return tuple(out)
