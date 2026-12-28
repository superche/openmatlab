"""Nightly corpus filing when ``triage --milestone`` names an inactive or missing title."""

from __future__ import annotations

import json

import pytest

from openmatlab.qa.corpus import triage as T

pytestmark = pytest.mark.unit

REQUESTED = "Real-script compatibility gate"
RECS = [
    {"id": "b", "status": "error", "category": "missing-builtin", "key": "strmatch"},
    {"id": "c", "status": "error", "category": "missing-builtin", "key": "strmatch"},
    {"id": "f", "status": "crash", "category": "internal-crash", "key": "TypeError"},
]


@pytest.fixture(autouse=True)
def _no_real_gh(monkeypatch):
    def boom(args):
        raise AssertionError(f"real gh must not run: {args}")

    monkeypatch.setattr(T, "_gh", boom)


def _groups():
    return T.group(RECS)


def _milestone_of(args):
    if "--milestone" not in args:
        return None
    return args[args.index("--milestone") + 1]


def _gh_error(stderr: str) -> RuntimeError:
    """Match ``_gh``: ``gh issue create:`` plus stderr truncated to 200 chars."""
    return RuntimeError(f"gh issue create: {stderr.strip()[:200]}")


class FakeGh:
    """In-memory gh: ``issue list`` / ``issue create`` only. Never talks to GitHub."""

    def __init__(self, existing=None, *, open_milestones=(), create_error=None,
                 land_then_refuse_milestone=False):
        self.existing = list(existing or [])
        self.open_milestones = set(open_milestones)
        self.create_error = create_error
        self.land_then_refuse_milestone = land_then_refuse_milestone
        self.calls = []
        self.created = []

    def __call__(self, args):
        self.calls.append(list(args))
        if args[:2] == ["issue", "list"]:
            return json.dumps(self.existing)
        if args[:2] != ["issue", "create"]:
            raise AssertionError(f"unexpected gh call: {args}")
        if self.create_error is not None:
            raise self.create_error
        ms = _milestone_of(args)
        if ms is not None and ms not in self.open_milestones:
            if self.land_then_refuse_milestone:
                self._land(args)
            stderr = f"could not add to milestone '{ms}': '{ms}' not found"
            raise _gh_error(stderr)
        return self._land(args)

    def _land(self, args):
        self.created.append(list(args))
        num = 900 + len(self.created)
        body = args[args.index("--body") + 1]
        self.existing.append({"number": num, "body": body})
        return f"https://github.com/o/r/issues/{num}\n"


def test_open_milestone_create_args_stay_the_same():
    gs = _groups()
    gh = FakeGh(open_milestones={REQUESTED, T.CORE_BACKLOG})
    done = T.file_issues(gs, min_count=1, milestone=REQUESTED, gh=gh)
    assert [a for _, _, a in done] == ["filed", "filed"]
    assert gh.calls[0][:2] == ["issue", "list"]
    creates = [c for c in gh.calls if c[:2] == ["issue", "create"]]
    assert len(creates) == 2
    assert all(c[:2] == ["issue", "list"] or c[:2] == ["issue", "create"] for c in gh.calls)
    for g, args in zip(gs, creates):
        assert args[:2] == ["issue", "create"]
        assert args[args.index("--title") + 1] == g.title
        assert args[args.index("--body") + 1] == g.body()
        assert "--label" in args and "corpus" in args
        assert _milestone_of(args) == REQUESTED
        if g.category in T.P0:
            assert "p0" in args
        else:
            assert "p0" not in args
    assert all(_milestone_of(c) != T.CORE_BACKLOG for c in creates)


def test_inactive_milestone_falls_back_to_core_backlog():
    gh = FakeGh(open_milestones={T.CORE_BACKLOG})
    done = T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh)
    assert all(a == "filed" for _, _, a in done)
    creates = [c for c in gh.created]
    assert creates
    assert all(_milestone_of(c) == T.CORE_BACKLOG for c in creates)
    assert len(creates) == len(done)


def test_missing_milestone_falls_back_to_core_backlog():
    gh = FakeGh(open_milestones={T.CORE_BACKLOG})
    done = T.file_issues(_groups(), min_count=1, milestone="no-such-milestone-title", gh=gh)
    assert all(a == "filed" for _, _, a in done)
    assert all(_milestone_of(c) == T.CORE_BACKLOG for c in gh.created)


def test_core_backlog_unavailable_files_without_milestone():
    gh = FakeGh(open_milestones=())
    done = T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh)
    assert all(a == "filed" for _, _, a in done)
    assert gh.created
    assert all(_milestone_of(c) is None for c in gh.created)
    assert len(gh.created) == len(done)


def test_requested_core_backlog_unavailable_files_without_milestone():
    gh = FakeGh(open_milestones=())
    done = T.file_issues(_groups(), min_count=1, milestone=T.CORE_BACKLOG, gh=gh)
    assert all(a == "filed" for _, _, a in done)
    assert all(_milestone_of(c) is None for c in gh.created)


@pytest.mark.parametrize("stderr", [
    "HTTP 401: Bad credentials (https://api.github.com/graphql)",
    "error connecting to api.github.com\ncheck your internet connection or https://githubstatus.com",
    "API rate limit exceeded for installation.",
    "HTTP 403: Resource not accessible by integration (https://api.github.com/graphql)",
    "could not add label 'corpus': 'corpus' not found",
    "GraphQL: Could not resolve to a Repository with the name 'o/r'.",
])
def test_unrelated_gh_errors_still_raise(stderr):
    gh = FakeGh(open_milestones={REQUESTED, T.CORE_BACKLOG}, create_error=_gh_error(stderr))
    with pytest.raises(RuntimeError, match="gh issue create:"):
        T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh)
    assert not gh.created
    creates = [c for c in gh.calls if c[:2] == ["issue", "create"]]
    assert len(creates) == 1
    assert _milestone_of(creates[0]) == REQUESTED


def test_truncated_milestone_stderr_still_falls_back():
    long_title = "M" * 180
    stderr = f"could not add to milestone '{long_title}': '{long_title}' not found"
    assert len(stderr) > 200
    gh = FakeGh(open_milestones={T.CORE_BACKLOG})

    orig = gh.__call__

    def wrapped(args):
        if args[:2] == ["issue", "create"] and _milestone_of(args) == long_title:
            gh.calls.append(list(args))
            raise _gh_error(stderr)
        return orig(args)

    done = T.file_issues(_groups(), min_count=1, milestone=long_title, gh=wrapped)
    assert all(a == "filed" for _, _, a in done)
    assert all(_milestone_of(c) == T.CORE_BACKLOG for c in gh.created)


def test_fallback_does_not_duplicate_when_create_already_landed():
    gh = FakeGh(open_milestones={T.CORE_BACKLOG}, land_then_refuse_milestone=True)
    done = T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh)
    markers = [g.marker for g, _, _ in done]
    assert len(markers) == len(set(markers))
    bodies = [c[c.index("--body") + 1] for c in gh.created]
    assert len(bodies) == len(set(bodies))
    assert len(gh.created) == len(done)
    # A later pass must also stay at one issue per group.
    gh2_existing = list(gh.existing)
    gh_again = FakeGh(gh2_existing, open_milestones={T.CORE_BACKLOG})
    again = T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh_again)
    assert all(a == "exists" for _, _, a in again)
    assert not gh_again.created


def test_second_filing_pass_creates_nothing():
    gh = FakeGh(open_milestones={T.CORE_BACKLOG})
    first = T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh)
    n = len(gh.created)
    second = T.file_issues(_groups(), min_count=1, milestone=REQUESTED, gh=gh)
    assert all(a == "exists" for _, _, a in second)
    assert len(gh.created) == n
    assert {num for _, num, _ in first} == {num for _, num, _ in second}


def test_no_milestone_makes_no_extra_gh_calls():
    gh = FakeGh(open_milestones={REQUESTED, T.CORE_BACKLOG})
    done = T.file_issues(_groups(), min_count=1, gh=gh)
    assert all(a == "filed" for _, _, a in done)
    assert gh.calls[0][:2] == ["issue", "list"]
    assert all(c[:2] in (["issue", "list"], ["issue", "create"]) for c in gh.calls)
    assert all(_milestone_of(c) is None for c in gh.created)
    assert sum(1 for c in gh.calls if c[:2] == ["issue", "list"]) == 1


def test_dry_run_with_milestone_makes_no_extra_gh_calls():
    gh = FakeGh(open_milestones=())
    done = T.file_issues(_groups(), min_count=1, dry_run=True, milestone=REQUESTED, gh=gh)
    assert all(a == "would-file" for _, _, a in done)
    assert gh.calls == [["issue", "list", "--label", T.LABEL, "--state", "all",
                         "--limit", "1000", "--json", "number,body"]]
    assert not gh.created


def test_min_count_limit_labels_titles_bodies_unchanged():
    gs = _groups()
    gh = FakeGh(open_milestones={T.CORE_BACKLOG})
    done = T.file_issues(gs, min_count=2, limit=1, milestone=REQUESTED, gh=gh)
    filed = [(g, n, a) for g, n, a in done if a != "exists"]
    assert len(filed) == 1
    g, _, act = filed[0]
    assert act == "filed" and g.key == "strmatch" and g.count == 2
    args = gh.created[0]
    assert args[args.index("--title") + 1] == g.title
    assert args[args.index("--body") + 1] == g.body()
    assert f"<!-- {g.marker} -->" in g.body()
    crash = T.file_issues(gs, min_count=2, milestone=REQUESTED, gh=FakeGh(open_milestones={T.CORE_BACKLOG}))
    keys = {g.key for g, _, _ in crash}
    assert keys == {"strmatch", "TypeError"}
