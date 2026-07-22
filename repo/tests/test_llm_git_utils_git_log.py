"""Unit-тесты commit-log функций в llm_git_utils.git.diff_format."""

import unittest

from llm_git_utils.git.executor import GitError
from llm_git_utils.git.diff_format import FIELD_SEP, parse_commit_log_line, validate_commit_hashes


class TestParseCommitLogLine(unittest.TestCase):
    def test_empty_returns_none(self):
        self.assertIsNone(parse_commit_log_line(""))

    def test_valid_line(self):
        line = (
            "a" * 40
            + FIELD_SEP
            + "abcdef1"
            + FIELD_SEP
            + "Alice"
            + FIELD_SEP
            + "fix bug"
            + FIELD_SEP
            + "2025-01-01 12:00:00 +0000"
        )
        parsed = parse_commit_log_line(line)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.author, "Alice")

    def test_invalid_hash_redacted(self):
        line = "zzz" + FIELD_SEP + "fff" + FIELD_SEP + "A" + FIELD_SEP + "msg" + FIELD_SEP + "d"
        parsed = parse_commit_log_line(line)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.full_hash, "[INVALID_HASH]")


class TestValidateCommitHashes(unittest.TestCase):
    def test_bad_hash_raises(self):
        with self.assertRaises(GitError):
            validate_commit_hashes(["bad!"])


if __name__ == "__main__":
    unittest.main()
