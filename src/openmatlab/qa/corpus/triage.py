"""Failure groups and deduplicated ``corpus`` issue filing (M12 C10, Epic #764).

``group(records)`` collapses failures by ``(category, key)``. ``file_issues(groups)`` opens one
GitHub issue labelled ``corpus`` per group that has no issue yet; the dedup marker
``corpus-group: <category>|<key>`` sits in the issue body and is searched in every state, so a
group is filed once, ever. Filing uses the ``gh`` CLI and is opt-in (``triage --file``).
"""

from __future__ import annotations

import json
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

NOT_FAILURES = ("pass", "deferred", "corpus-noise", "")
LABEL = "corpus"
P0 = ("internal-crash",)
CORE_BACKLOG = "Core backlog"
# gh resolves --milestone against open titles before IssueCreate. Inactive or missing
# titles both surface as this prefix; ``_gh`` truncates stderr to 200 chars, so match
# the prefix rather than the trailing ``not found``.
_MILESTONE_UNAVAILABLE = "could not add to milestone"


@dataclass
class Group:
    category: str
    key: str
    ids: List[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.ids)

    @property
    def marker(self) -> str:
        return f"corpus-group: {self.category}|{self.key}"

    @property
    def title(self) -> str:
        return f"[corpus] {self.category}: {self.key[:90]} ({self.count} entr{'y' if self.count == 1 else 'ies'})"

    def body(self) -> str:
        ex = "\n".join(f"- `{i}`" for i in self.ids[:20])
        more = f"\n- ... and {self.count - 20} more" if self.count > 20 else ""
        return (f"Auto-filed by `python -m openmatlab.qa.corpus triage --file` from `docs/corpus/results.json` "
                f"(M12, Epic #764).\n\nCategory: `{self.category}`\nKey: `{self.key}`\nEntries: {self.count}\n\n"
                f"{ex}{more}\n\nReproduce: `python -m openmatlab.qa.corpus fetch && python -m openmatlab.qa.corpus run`.\n\n"
                f"<!-- {self.marker} -->\n")


def group(records: Sequence[dict]) -> List[Group]:
    """Failure groups sorted by size (desc), then category and key."""
    acc: Dict[tuple, Group] = {}
    for r in records:
        cat = r.get("category", "") or ""
        if r.get("status") in ("pass", "n/a") or cat.split(":", 1)[0] in NOT_FAILURES:
            continue
        k = (cat, str(r.get("key", "") or ""))
        acc.setdefault(k, Group(*k)).ids.append(str(r.get("id", r.get("name", ""))))
    gs = list(acc.values())
    for g in gs:
        g.ids.sort()
    return sorted(gs, key=lambda g: (-g.count, g.category, g.key))


def _gh(args: List[str]) -> str:
    try:
        p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"gh failed: {exc}") from None
    if p.returncode:
        raise RuntimeError(f"gh {' '.join(args[:2])}: {p.stderr.strip()[:200]}")
    return p.stdout


def existing_markers(gh: Callable[[List[str]], str] = _gh) -> Dict[str, int]:
    """Dedup markers of every ``corpus`` issue (open or closed) -> issue number."""
    out = gh(["issue", "list", "--label", LABEL, "--state", "all", "--limit", "1000", "--json", "number,body"])
    found = {}
    for it in json.loads(out or "[]"):
        for line in (it.get("body") or "").splitlines():
            line = line.strip()
            if line.startswith("<!-- corpus-group: "):
                found[line[5:-4].strip()] = it["number"]
    return found


def _create_args(g: Group, milestone: Optional[str]) -> List[str]:
    args = ["issue", "create", "--title", g.title, "--body", g.body(), "--label", LABEL]
    if g.category in P0:
        args += ["--label", "p0"]
    if milestone:
        args += ["--milestone", milestone]
    return args


def _issue_number(url: str) -> Optional[int]:
    tail = url.rsplit("/", 1)[-1]
    return int(tail) if tail.isdigit() else None


def _milestone_unavailable(exc: BaseException) -> bool:
    return _MILESTONE_UNAVAILABLE in str(exc)


def _fallback_targets(requested: Optional[str], unavailable: set) -> List[Optional[str]]:
    """Open requested title, else ``Core backlog``, else no milestone."""
    if not requested:
        return [None]
    targets: List[Optional[str]] = []
    if requested not in unavailable:
        targets.append(requested)
    if requested != CORE_BACKLOG and CORE_BACKLOG not in unavailable:
        targets.append(CORE_BACKLOG)
    targets.append(None)
    return targets


def _file_one(g: Group, milestone: Optional[str], gh: Callable[[List[str]], str],
              have: Dict[str, int], unavailable: set) -> tuple:
    """Create one issue; fall back only when gh reports the milestone unavailable.

    gh looks the milestone up before creating, so a refused title does not open an
    issue. Markers are re-read before any retry so a create that did land cannot
    be filed twice. Unrelated ``RuntimeError`` values still propagate.
    """
    last: Optional[BaseException] = None
    for target in _fallback_targets(milestone, unavailable):
        try:
            url = gh(_create_args(g, target)).strip().splitlines()[-1]
            return _issue_number(url), "filed"
        except RuntimeError as exc:
            last = exc
            if target is None or not _milestone_unavailable(exc):
                raise
            unavailable.add(target)
            have.update(existing_markers(gh))
            if g.marker in have:
                return have[g.marker], "exists"
    raise last  # pragma: no cover — chain always ends with a no-milestone attempt


def file_issues(groups: Sequence[Group], *, min_count: int = 1, limit: int = 50, dry_run: bool = False,
                milestone: Optional[str] = None, gh: Callable[[List[str]], str] = _gh) -> List[tuple]:
    """File new groups; returns ``[(group, issue-or-None, action)]`` with action ``filed|exists|would-file``.

    When ``milestone`` is set and that title is inactive or missing, filing retries
    under ``Core backlog``, then with no milestone. Dry-run and a call with no
    ``milestone`` make no extra ``gh`` calls.
    """
    have = existing_markers(gh)
    done = []
    unavailable: set = set()
    for g in groups:
        if g.count < min_count and g.category not in P0:
            continue
        if g.marker in have:
            done.append((g, have[g.marker], "exists"))
            continue
        if len([d for d in done if d[2] != "exists"]) >= limit:
            break
        if dry_run:
            done.append((g, None, "would-file"))
            continue
        if milestone:
            num, action = _file_one(g, milestone, gh, have, unavailable)
            have[g.marker] = num
            done.append((g, num, action))
            continue
        url = gh(_create_args(g, None)).strip().splitlines()[-1]
        num = _issue_number(url)
        have[g.marker] = num
        done.append((g, num, "filed"))
    return done
