"""Unit-тесты для llm_git_utils.git.sources."""

import unittest
from unittest.mock import patch

from llm_git_utils.git.diff_format import FIELD_SEP
from llm_git_utils.git.sources import (
    CountSource,
    ForkSource,
    HashesSource,
    get_commits,
    get_full_diff,
    get_name_status,
)


def _commit_line(full_hash: str, short_hash: str = "abc1234") -> str:
    return FIELD_SEP.join([full_hash, short_hash, "Alice", "msg", "2025-01-01 00:00:00 +0000"])


class TestCountSource(unittest.TestCase):
    @patch("llm_git_utils.git.sources.run_git")
    def test_commits(self, mock_run_git):
        mock_run_git.return_value = _commit_line("a" * 40)
        source = CountSource(1)
        commits = get_commits(source)
        self.assertEqual(len(commits), 1)
        self.assertEqual(commits[0].author, "Alice")


class TestHashesSource(unittest.TestCase):
    @patch("llm_git_utils.git.sources._has_parent", return_value=True)
    @patch("llm_git_utils.git.sources.run_git")
    def test_full_diff_uses_hashes(self, mock_run_git, _mock_has_parent):
        # log, diff for first hash, log, diff for second hash
        mock_run_git.side_effect = [
            _commit_line("a" * 40),
            _commit_line("b" * 40),
            "diff1",
            "diff2",
        ]
        source = HashesSource(["aaa1", "bbb2"])
        _ = get_commits(source)
        diff = get_full_diff(source, [])
        self.assertIn("diff1", diff)
        self.assertIn("diff2", diff)


class TestForkSource(unittest.TestCase):
    @patch("llm_git_utils.git.sources.iter_non_merge_first_parent_commits")
    @patch("llm_git_utils.git.sources.run_git")
    def test_name_status_uses_aggregate_range_diff(self, mock_run_git, mock_iter):
        mock_iter.return_value = ["c3", "c2", "c1"]
        mock_run_git.return_value = "M\tfile1.py\nA\tfile2.py\n"
        source = ForkSource("forksha")
        statuses = get_name_status(source, [])
        self.assertEqual(len(statuses), 2)
        mock_run_git.assert_called_once()
        self.assertEqual(mock_run_git.call_args[0][:4], ("diff", "--name-status", "forksha", "HEAD"))
        self.assertEqual(source.range_base, "forksha")

    @patch("llm_git_utils.git.sources.iter_non_merge_first_parent_commits")
    @patch("llm_git_utils.git.sources.run_git")
    def test_full_diff_uses_aggregate_range_not_per_commit(self, mock_run_git, mock_iter):
        mock_iter.return_value = ["c2", "c1"]
        mock_run_git.return_value = "net diff only\n"
        source = ForkSource("forksha")
        diff = get_full_diff(source, [])
        self.assertEqual(diff, "net diff only\n")
        mock_run_git.assert_called_once()
        self.assertEqual(mock_run_git.call_args[0][:3], ("diff", "forksha", "HEAD"))


if __name__ == "__main__":
    unittest.main()
