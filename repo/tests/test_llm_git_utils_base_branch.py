"""Unit-тесты для llm_git_utils.git.sources (base-branch helpers)."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Optional
from unittest.mock import MagicMock, patch

import sys

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.git import sources as base_branch
from llm_git_utils.git.executor import GitError


def _ok(stdout: str = "", rc: int = 0) -> subprocess.CompletedProcess:
    return MagicMock(returncode=rc, stdout=stdout, stderr="")


def _for_each_ref_target(args: tuple[str, ...]) -> Optional[str]:
    points_at = next((part.split("=", 1)[1] for part in args if part.startswith("--points-at=")), None)
    contains = next((part.split("=", 1)[1] for part in args if part.startswith("--contains=")), None)
    prefix = args[-1]
    if points_at and prefix == "refs/heads/":
        return f"heads_points_at:{points_at}"
    if points_at and prefix == "refs/remotes/origin/":
        return f"origin_points_at:{points_at}"
    if contains == "HEAD" and prefix == "refs/heads/":
        return "heads_contains"
    if contains == "HEAD" and prefix == "refs/remotes/origin/":
        return "origin_contains"
    if prefix == "refs/heads/":
        return "heads"
    if prefix == "refs/remotes/origin/":
        return "origin"
    return None


class TestFindParentBranch(unittest.TestCase):
    @patch.object(base_branch, "run_git_rc")
    def test_override_returns_immediately(self, mock_git: MagicMock):
        self.assertEqual(base_branch.find_parent_branch("main"), "main")
        mock_git.assert_not_called()

    @patch.object(base_branch, "run_git_rc")
    def test_prefers_branch_with_fewest_commits_not_develop(self, mock_git: MagicMock):
        """bugfix от эпика: у epic меньше коммитов до HEAD, чем у develop."""

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("bugfix/feat\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("head_sha\nolder_sha\n")
            target = _for_each_ref_target(args)
            if target == "heads_points_at:older_sha":
                return _ok("epic/SCM-1\n")
            if target == "origin_points_at:older_sha":
                return _ok("")
            if target == "heads_contains":
                return _ok("bugfix/feat\ndevelop\nepic/SCM-1\n")
            if target == "heads":
                return _ok("bugfix/feat\ndevelop\nepic/SCM-1\n")
            if target in ("origin_contains", "origin"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in ("develop", "epic/SCM-1", "bugfix/feat", "other"):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in ("develop", "epic/SCM-1", "bugfix/feat"):
                tips = {
                    "develop": "old_dev_base",
                    "epic/SCM-1": "older_sha",
                    "bugfix/feat": "head_sha",
                }
                return _ok(f"{tips[args[1]]}\n")
            if args[:3] == ("merge-base", "--is-ancestor", "epic/SCM-1"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "epic/SCM-1":
                return _ok("older_sha\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                range_spec = args[3]
                if range_spec == "epic/SCM-1..HEAD":
                    return _ok("4\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "epic/SCM-1")
        self.assertEqual(resolution.method, "branch_hierarchy")
        self.assertEqual(resolution.confidence, "medium")
        self.assertEqual(resolution.hierarchy_matched_pattern, "bugfix/*")
        self.assertEqual(resolution.hierarchy_candidates, ("epic/*",))

    @patch.object(base_branch, "run_git_rc")
    def test_prefers_parent_feature_over_origin_main(self, mock_git: MagicMock):
        """Ветка от feature: origin/main не должен захватывать всю историю."""

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("bugfix/child\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("child_tip\nparent_tip\n")
            target = _for_each_ref_target(args)
            if target == "heads_points_at:parent_tip":
                return _ok("feature/parent\n")
            if target == "origin_points_at:parent_tip":
                return _ok("origin/feature/parent\n")
            if target in ("heads_contains", "heads", "origin_contains", "origin"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in ("feature/parent", "origin/feature/parent", "main", "master", "develop"):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in ("feature/parent", "origin/feature/parent"):
                return _ok("parent_tip\n")
            if args[:3] == ("merge-base", "--is-ancestor", "feature/parent"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "feature/parent":
                return _ok("parent_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent") and args[3] == "feature/parent..HEAD":
                return _ok("1\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "feature/parent")
        self.assertEqual(resolution.method, "closest_ancestor_branch")

    @patch.object(base_branch, "run_git_rc")
    def test_prefers_remote_parent_when_local_copy_missing(self, mock_git: MagicMock):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("bugfix/child\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("child_tip\nparent_tip\n")
            target = _for_each_ref_target(args)
            if target == "heads_points_at:parent_tip":
                return _ok("")
            if target == "origin_points_at:parent_tip":
                return _ok("origin/feature/parent\n")
            if target in ("heads_contains", "heads", "origin_contains", "origin"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in ("origin/feature/parent", "main", "master", "develop"):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] == "origin/feature/parent":
                return _ok("parent_tip\n")
            if args[:3] == ("merge-base", "--is-ancestor", "origin/feature/parent"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "origin/feature/parent":
                return _ok("parent_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent") and args[3] == "origin/feature/parent..HEAD":
                return _ok("1\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "origin/feature/parent")
        self.assertEqual(resolution.method, "closest_ancestor_branch")

    @patch.object(base_branch, "run_git_rc")
    def test_closest_by_rev_list_count(self, mock_git: MagicMock):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("feature\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("head_tip\n")
            target = _for_each_ref_target(args)
            if target in ("heads_points_at:head_tip", "origin_points_at:head_tip"):
                return _ok("")
            if target == "heads_contains":
                return _ok("")
            if target == "heads":
                return _ok("feature\nother\n")
            if target in ("origin_contains", "origin"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] == "other":
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in ("feature", "other"):
                return _ok("head_tip\n" if args[1] == "feature" else "base_sha\n")
            if args[:3] == ("merge-base", "--is-ancestor", "other"):
                return _ok("", 1)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "other":
                return _ok("base_sha\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                return _ok("3\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        self.assertEqual(base_branch.find_parent_branch(None), "other")

    @patch.object(base_branch, "run_git_rc")
    def test_parent_branch_name_for_suffixed_feature(self, mock_git: MagicMock):
        """feature/foo_2 → feature/foo через имя, даже без --points-at на fork."""
        parent = "feature/SCM-91368_llm_review_benchmark_broken_feature"
        current = "feature/SCM-91368_llm_review_benchmark_broken_feature_2"
        fork_sha = "b15b07b9646"
        parent_tip = fork_sha
        develop_tip = "2f757c149ef9"

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok(f"{current}\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok(f"7be13c016c0\n{fork_sha}\n")
            target = _for_each_ref_target(args)
            if target and target.startswith(("heads_points_at:", "origin_points_at:")):
                return _ok("")
            if target == "heads_contains":
                return _ok(f"{current}\n{parent}\ndevelop\n")
            if target == "heads":
                return _ok(f"{current}\n{parent}\ndevelop\n")
            if target in ("origin_contains", "origin"):
                return _ok(f"origin/{parent.split('/', 1)[1]}\n" if False else "")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in (parent, "develop", current):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in (parent, "develop", current):
                tips = {parent: parent_tip, "develop": develop_tip, current: "7be13c016c0"}
                return _ok(f"{tips[args[1]]}\n")
            if args[:3] == ("merge-base", "--is-ancestor", parent):
                return _ok("", 0)
            if args[:3] == ("merge-base", "--is-ancestor", "develop"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == parent:
                return _ok(f"{fork_sha}\n")
            if args[:2] == ("merge-base", "HEAD") and args[2] == "develop":
                return _ok(f"{develop_tip}\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                range_spec = args[3]
                if range_spec == f"{parent}..HEAD":
                    return _ok("1\n")
                if range_spec == f"{fork_sha}..HEAD":
                    return _ok("1\n")
                if range_spec == f"{develop_tip}..HEAD":
                    return _ok("2\n")
                if range_spec == "develop..HEAD":
                    return _ok("2\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, parent)
        self.assertEqual(resolution.fork_point, fork_sha)
        self.assertIn(
            resolution.method,
            ("closest_ancestor_branch", "parent_branch_name", "related_ancestor_branch"),
        )
        self.assertEqual(resolution.confidence, "medium")

    @patch.object(base_branch, "run_git_rc")
    def test_prefers_upstream_tracking(self, mock_git: MagicMock):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref") and args[2] == "HEAD":
                return _ok("feature/x\n")
            if args[:2] == ("rev-parse", "--abbrev-ref") and args[2] == "@{upstream}":
                return _ok("origin/main\n")
            if args[:2] == ("rev-parse", "--verify"):
                return _ok("abc\n")
            if args[:2] == ("merge-base", "HEAD"):
                return _ok("forkabc\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "origin/main")
        self.assertEqual(resolution.method, "upstream_tracking")
        self.assertEqual(resolution.confidence, "high")

    @patch.object(base_branch, "find_llm_review_config_dir", return_value=None)
    @patch.object(base_branch, "run_git_rc")
    def test_feature_self_upstream_uses_hierarchy_epic(
        self,
        mock_git: MagicMock,
        _mock_config: MagicMock,
    ):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("origin/feature/paywall\n")
                return _ok("feature/paywall\n")
            if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                return _ok("")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("feature_tip\n")
            target = _for_each_ref_target(args)
            if target == "heads":
                return _ok("epic/paywall\n")
            if target:
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                return _ok(
                    "sha\n" if args[2] == "epic/paywall" else "",
                    0 if args[2] == "epic/paywall" else 1,
                )
            if args[0] == "rev-parse" and args[1] == "epic/paywall":
                return _ok("epic_tip\n")
            if args[:3] == ("merge-base", "--is-ancestor", "epic/paywall"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "epic/paywall":
                return _ok("epic_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                if args[3] == "epic/paywall..HEAD":
                    return _ok("2\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "epic/paywall")
        self.assertEqual(resolution.fork_point, "epic_tip")
        self.assertEqual(resolution.method, "branch_hierarchy")
        self.assertEqual(resolution.hierarchy_matched_pattern, "feature/*")
        self.assertEqual(resolution.hierarchy_candidates, ("epic/*",))

    @patch.object(base_branch, "find_llm_review_config_dir", return_value=None)
    @patch.object(base_branch, "run_git_rc")
    def test_bugfix_and_tests_branches_use_hierarchy_epic(
        self,
        mock_git: MagicMock,
        _mock_config: MagicMock,
    ):
        current = "bugfix/paywall"

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok(f"origin/{current}\n")
                return _ok(f"{current}\n")
            if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                return _ok("")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("branch_tip\n")
            target = _for_each_ref_target(args)
            if target == "heads":
                return _ok("epic/premium\n")
            if target:
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                return _ok(
                    "sha\n" if args[2] == "epic/premium" else "",
                    0 if args[2] == "epic/premium" else 1,
                )
            if args[0] == "rev-parse" and args[1] == "epic/premium":
                return _ok("epic_tip\n")
            if args[:3] == ("merge-base", "--is-ancestor", "epic/premium"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "epic/premium":
                return _ok("epic_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                if args[3] == "epic/premium..HEAD":
                    return _ok("1\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        for branch, pattern in (("bugfix/paywall", "bugfix/*"), ("tests/router", "tests/*")):
            with self.subTest(branch=branch):
                current = branch
                resolution = base_branch.resolve_base_branch()
                self.assertEqual(resolution.base_branch, "epic/premium")
                self.assertEqual(resolution.method, "branch_hierarchy")
                self.assertEqual(resolution.hierarchy_matched_pattern, pattern)

    @patch.object(base_branch, "find_llm_review_config_dir", return_value=None)
    @patch.object(base_branch, "run_git_rc")
    def test_hierarchy_parent_wins_over_inherited_recent_merge(
        self,
        mock_git: MagicMock,
        _mock_config: MagicMock,
    ):
        current = "feature/llm_review_broken_feature"
        epic = "epic/llm_review_benchmark"
        release = "origin/release/4.20.0"
        head_sha = "c95bcaa4345"
        epic_tip = "aa277d14266"
        inherited_merge = "fdcde671f4a"
        autobump_sha = "cb70fbccfd6"
        release_tip = "db99d0fbac12"

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok(f"{current}\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok(f"{head_sha}\n{epic_tip}\n{inherited_merge}\n{autobump_sha}\n")
            if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                rev = args[5] if len(args) > 5 else ""
                if rev == f"{epic_tip}..HEAD":
                    return _ok("")
                if rev == "HEAD":
                    return _ok(f"{inherited_merge} {autobump_sha} {release_tip}\n")
                return _ok("")
            target = _for_each_ref_target(args)
            if target == f"heads_points_at:{epic_tip}":
                return _ok(f"{epic}\n")
            if target == f"origin_points_at:{release_tip}":
                return _ok(f"{release}\n")
            if target and target.startswith(("heads_points_at:", "origin_points_at:")):
                return _ok("")
            if target == "heads":
                return _ok(f"{current}\n{epic}\n")
            if target == "origin":
                return _ok(f"{release}\n")
            if target in ("heads_contains", "origin_contains"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in (current, epic, release):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in (current, epic, release):
                tips = {current: head_sha, epic: epic_tip, release: release_tip}
                return _ok(f"{tips[args[1]]}\n")
            if args[:3] == ("merge-base", "--is-ancestor", epic):
                return _ok("", 0)
            if args[:3] == ("merge-base", "--is-ancestor", release):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == epic:
                return _ok(f"{epic_tip}\n")
            if args[:2] == ("merge-base", "HEAD") and args[2] == release:
                return _ok("release_fork\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                range_spec = args[3]
                if range_spec == f"{epic}..HEAD":
                    return _ok("1\n")
                if range_spec == f"{release}..HEAD":
                    return _ok("3\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, epic)
        self.assertEqual(resolution.fork_point, epic_tip)
        self.assertEqual(resolution.method, "branch_hierarchy")
        self.assertEqual(resolution.hierarchy_matched_pattern, "feature/*")

    @patch.object(base_branch, "find_llm_review_config_dir", return_value=None)
    @patch.object(base_branch, "run_git_rc")
    def test_epic_self_upstream_uses_hierarchy_develop(
        self,
        mock_git: MagicMock,
        _mock_config: MagicMock,
    ):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("origin/epic/premium\n")
                return _ok("epic/premium\n")
            if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                return _ok("")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("epic_tip\n")
            target = _for_each_ref_target(args)
            if target:
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                return _ok("sha\n" if args[2] == "develop" else "", 0 if args[2] == "develop" else 1)
            if args[:3] == ("merge-base", "--is-ancestor", "develop"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "develop":
                return _ok("develop_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                if args[3] == "develop..HEAD":
                    return _ok("1\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "develop")
        self.assertEqual(resolution.fork_point, "develop_tip")
        self.assertEqual(resolution.method, "branch_hierarchy")
        self.assertEqual(resolution.hierarchy_matched_pattern, "epic/*")
        self.assertEqual(resolution.hierarchy_candidates, ("develop",))

    @patch.object(base_branch, "find_llm_review_config_dir", return_value=None)
    @patch.object(base_branch, "run_git_rc")
    def test_develop_self_upstream_uses_hierarchy_master(
        self,
        mock_git: MagicMock,
        _mock_config: MagicMock,
    ):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("origin/develop\n")
                return _ok("develop\n")
            if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                return _ok("")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("develop_tip\n")
            target = _for_each_ref_target(args)
            if target:
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                return _ok("sha\n" if args[2] == "master" else "", 0 if args[2] == "master" else 1)
            if args[:3] == ("merge-base", "--is-ancestor", "master"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "master":
                return _ok("master_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                if args[3] == "master..HEAD":
                    return _ok("1\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "master")
        self.assertEqual(resolution.fork_point, "master_tip")
        self.assertEqual(resolution.method, "branch_hierarchy")
        self.assertEqual(resolution.hierarchy_matched_pattern, "develop")

    @patch.object(base_branch, "run_git_rc")
    def test_malformed_branch_hierarchy_config_fails_clearly(self, mock_git: MagicMock):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / ".llm-review"
            config_dir.mkdir()
            (config_dir / "branch_hierarchy.json").write_text(
                '{"default_bases": ["develop"], "parents": []}\n',
                encoding="utf-8",
            )

            def side_effect(*args: str):
                if args[:2] == ("rev-parse", "--abbrev-ref"):
                    if args[2] == "@{upstream}":
                        return _ok("", 1)
                    return _ok("feature/paywall\n")
                if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                    return _ok("")
                if args[:3] == ("rev-list", "--first-parent", "-n100"):
                    return _ok("feature_tip\n")
                target = _for_each_ref_target(args)
                if target:
                    return _ok("")
                return _ok("", 1)

            mock_git.side_effect = side_effect
            with patch.object(base_branch, "find_llm_review_config_dir", return_value=config_dir):
                with self.assertRaises(GitError) as ctx:
                    base_branch.resolve_base_branch()
            self.assertIn("branch_hierarchy.json", ctx.exception.stderr)
            self.assertIn("parents", ctx.exception.stderr)

    @patch.object(base_branch, "run_git_rc")
    def test_prefers_recent_merge_parent_branch_over_main(self, mock_git: MagicMock):
        current = "lab/merge/main-advanced-regression"
        merged_base = "lab/merge/main-advance"

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok(f"{current}\n")
            if args[:5] == ("rev-list", "--parents", "--first-parent", "--merges", "-n100"):
                return _ok("merge_sha feature_tip main_advance_tip\n")
            target = _for_each_ref_target(args)
            if target == "heads_points_at:main_advance_tip":
                return _ok(f"{merged_base}\n")
            if target == "origin_points_at:main_advance_tip":
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in (merged_base, "main"):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] == merged_base:
                return _ok("main_advance_tip\n")
            if args[:3] == ("merge-base", "--is-ancestor", merged_base):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == merged_base:
                return _ok("main_advance_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                if args[3] == f"{merged_base}..HEAD":
                    return _ok("2\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, merged_base)
        self.assertEqual(resolution.fork_point, "main_advance_tip")
        self.assertEqual(resolution.method, "recent_merge_parent_branch")
        self.assertEqual(resolution.confidence, "medium")

    @patch.object(base_branch, "run_git_rc")
    def test_falls_back_to_origin_main_when_only_default_exists(self, mock_git: MagicMock):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("feature\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("head_tip\n")
            target = _for_each_ref_target(args)
            if target in ("heads_points_at:head_tip", "origin_points_at:head_tip", "heads_contains", "origin_contains"):
                return _ok("")
            if target in ("heads", "origin"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify") and args[2] == "origin/main":
                return _ok("deadbeef\n")
            if args[:2] == ("rev-parse", "--verify") and args[2] == "origin/master":
                return _ok("", 1)
            if args[:2] == ("merge-base", "HEAD"):
                return _ok("forksha\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "origin/main")
        self.assertEqual(resolution.method, "remote_default_branch")
        self.assertEqual(resolution.confidence, "medium")

    @patch.object(base_branch, "run_git_rc")
    def test_cli_base_override(self, mock_git: MagicMock):
        mock_git.return_value = _ok("abc123\n")
        resolution = base_branch.resolve_base_branch(base_override="develop")
        self.assertEqual(resolution.base_branch, "develop")
        self.assertEqual(resolution.fork_point, "abc123")
        self.assertEqual(resolution.method, "cli_base_override")

    @patch.object(base_branch, "run_git_rc")
    def test_fork_point_override_only(self, mock_git: MagicMock):
        mock_git.return_value = _ok("deadbeef\n")
        resolution = base_branch.resolve_base_branch(fork_point_override="abc1234")
        self.assertEqual(resolution.fork_point, "deadbeef")
        self.assertEqual(resolution.method, "fork_point_override")
        self.assertTrue(resolution.warnings)

    @patch.object(base_branch, "run_git_rc")
    def test_skips_zero_count_branch_on_chain(self, mock_git: MagicMock):
        """Ветка с count=0 на цепочке не должна блокировать поиск дальше."""

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("bugfix/child\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("head_tip\nstale_tip\nparent_tip\n")
            target = _for_each_ref_target(args)
            if target == "heads_points_at:stale_tip":
                return _ok("stale/branch\n")
            if target == "heads_points_at:parent_tip":
                return _ok("feature/parent\n")
            if target in ("heads_contains", "origin_contains", "heads", "origin"):
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in ("stale/branch", "feature/parent"):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in ("stale/branch", "feature/parent"):
                tips = {"stale/branch": "stale_tip", "feature/parent": "parent_tip"}
                return _ok(f"{tips[args[1]]}\n")
            if args[:3] == ("merge-base", "--is-ancestor", "stale/branch"):
                return _ok("", 0)
            if args[:3] == ("merge-base", "--is-ancestor", "feature/parent"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == "feature/parent":
                return _ok("parent_tip\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                range_spec = args[3]
                if range_spec == "stale/branch..HEAD":
                    return _ok("0\n")
                if range_spec == "feature/parent..HEAD":
                    return _ok("2\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, "feature/parent")
        self.assertEqual(resolution.method, "closest_ancestor_branch")

    @patch.object(base_branch, "run_git_rc")
    def test_tied_feature_branches_pick_related_name(self, mock_git: MagicMock):
        """При равном count выбирается родитель по имени (foo_2 → foo), без None."""

        parent = "team/work_item"
        current = "team/work_item_2"

        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok(f"{current}\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("head_tip\n")
            target = _for_each_ref_target(args)
            if target in ("heads_points_at:head_tip", "origin_points_at:head_tip"):
                return _ok("")
            if target == "heads_contains":
                return _ok(f"{current}\n{parent}\nteam/other\n")
            if target == "origin_contains":
                return _ok("")
            if target == "heads":
                return _ok(f"{current}\n{parent}\nteam/other\n")
            if target == "origin":
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                if args[2] in (parent, "team/other", current):
                    return _ok("sha\n")
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] in (parent, "team/other", current):
                tips = {parent: "base_sha", "team/other": "base_sha", current: "head_tip"}
                return _ok(f"{tips[args[1]]}\n")
            if args[:3] == ("merge-base", "--is-ancestor", parent):
                return _ok("", 0)
            if args[:3] == ("merge-base", "--is-ancestor", "team/other"):
                return _ok("", 0)
            if args[:2] == ("merge-base", "HEAD") and args[2] == parent:
                return _ok("base_sha\n")
            if args[:3] == ("rev-list", "--count", "--first-parent"):
                return _ok("3\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.base_branch, parent)
        self.assertIn(
            resolution.method,
            ("closest_ancestor_branch", "related_ancestor_branch"),
        )

    @patch.object(base_branch, "run_git_rc")
    def test_fallback_low_confidence_warns(self, mock_git: MagicMock):
        def side_effect(*args: str):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                if args[2] == "@{upstream}":
                    return _ok("", 1)
                return _ok("lonely\n")
            if args[:3] == ("rev-list", "--first-parent", "-n100"):
                return _ok("lonely_tip\n")
            target = _for_each_ref_target(args)
            if target in ("heads_points_at:lonely_tip", "origin_points_at:lonely_tip", "heads_contains", "origin_contains"):
                return _ok("")
            if target == "heads":
                return _ok("lonely\n")
            if target == "origin":
                return _ok("")
            if args[:2] == ("rev-parse", "--verify"):
                return _ok("", 1)
            if args[0] == "rev-parse" and args[1] == "HEAD~1":
                return _ok("fallbacksha\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        resolution = base_branch.resolve_base_branch()
        self.assertEqual(resolution.confidence, "low")
        self.assertEqual(resolution.method, "fallback")
        self.assertTrue(resolution.warnings)


class TestForkAndCommits(unittest.TestCase):
    @patch.object(base_branch, "run_git_rc")
    def test_get_fork_point_merge_base(self, mock_git: MagicMock):
        mock_git.return_value = _ok("deadbeef\n")
        self.assertEqual(base_branch.get_fork_point("develop"), "deadbeef")
        mock_git.assert_called_with("merge-base", "HEAD", "develop")

    @patch.object(base_branch, "run_git_rc")
    def test_iter_non_merge_commits(self, mock_git: MagicMock):
        mock_git.return_value = _ok("aaa\nbbb\n")
        out = base_branch.iter_non_merge_first_parent_commits("fork123", "HEAD")
        self.assertEqual(out, ["aaa", "bbb"])
        mock_git.assert_called_with(
            "rev-list", "--first-parent", "--no-merges", "fork123..HEAD",
        )

    @patch.object(base_branch, "run_git_rc")
    def test_changed_files_from_commits(self, mock_git: MagicMock):
        def side_effect(*args: str):
            if args[0] == "diff-tree":
                sha = args[-1]
                if sha == "aaa":
                    return _ok("src/A.kt\n")
                if sha == "bbb":
                    return _ok("src/B.kt\nsrc/A.kt\n")
            return _ok("", 1)

        mock_git.side_effect = side_effect
        paths = base_branch.changed_files_from_commits(["aaa", "bbb"])
        self.assertCountEqual(paths, ["src/A.kt", "src/B.kt"])

    @patch.object(base_branch, "run_git_rc")
    def test_get_changed_files_uses_aggregate_diff(self, mock_git: MagicMock):
        mock_git.return_value = _ok("src/A.kt\nsrc/B.kt\n")
        paths = base_branch.get_changed_files("fork123")
        self.assertCountEqual(paths, ["src/A.kt", "src/B.kt"])
        mock_git.assert_called_once_with("diff", "--name-only", "fork123", "HEAD")


class TestResolveSource(unittest.TestCase):
    @patch.object(base_branch, "iter_non_merge_first_parent_commits", return_value=["sha1"])
    @patch.object(base_branch, "resolve_base_branch")
    def test_resolve_source_fork_mode(self, mock_resolve: MagicMock, _mock_rev_list: MagicMock):
        mock_resolve.return_value = base_branch.BaseBranchResolution(
            base_branch="main",
            fork_point="abc",
            confidence="high",
            method="cli_base_override",
        )
        source, count, resolution = base_branch.resolve_source(None, None, base_branch="main")
        self.assertEqual(source.kind, "hashes")
        self.assertEqual(count, 0)
        self.assertEqual(resolution.base_branch, "main")
        mock_resolve.assert_called_once_with(base_override="main", fork_point_override=None)


if __name__ == "__main__":
    unittest.main()
