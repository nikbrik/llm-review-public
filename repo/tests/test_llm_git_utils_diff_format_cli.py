"""Unit-тесты CLI `llm_git_utils.git.diff_format` (моки git)."""

import io
import unittest
from unittest.mock import MagicMock, patch

from llm_git_utils.git import diff_format as df


class TestDiffFormatCli(unittest.TestCase):
    def test_build_parser_defaults(self):
        p = df.build_parser()
        args = p.parse_args([])
        self.assertEqual(args.commits, 1)
        self.assertEqual(args.max_lines, 5000)
        self.assertIsNone(args.exclude)

    def test_build_parser_n_commits(self):
        p = df.build_parser()
        args = p.parse_args(["-n", "7"])
        self.assertEqual(args.commits, 7)

    @patch("llm_git_utils.git.sources.run_git")
    @patch.object(df, "run_git")
    def test_main_formats_diff_to_stdout(self, mock_run_git: MagicMock, mock_sources_run_git: MagicMock) -> None:
        diff_text = """diff --git a/foo.py b/foo.py
--- a/foo.py
+++ b/foo.py
@@ -1,3 +1,3 @@
 def a():
-    old
+    new
     pass
"""
        mock_run_git.side_effect = [
            "true\n",  # rev-parse --is-inside-work-tree
            "abc123\n",  # rev-parse HEAD~1
        ]
        mock_sources_run_git.side_effect = [diff_text, "M\tfoo.py\n"]
        buf = io.StringIO()
        with patch.object(df.sys, "stdout", buf):
            df.main(["-n", "1"])
        out = buf.getvalue()
        self.assertIn("foo.py", out)
        self.assertIn("ДОБАВЛЕНО", out)
        self.assertIn("УДАЛЕНО", out)
        calls = [c.args for c in mock_run_git.call_args_list]
        source_calls = [c.args for c in mock_sources_run_git.call_args_list]
        self.assertEqual(calls[0], ("rev-parse", "--is-inside-work-tree"))
        self.assertEqual(calls[1], ("rev-parse", "HEAD~1"))
        self.assertEqual(source_calls[0][:3], ("diff", "HEAD~1", "HEAD"))
        self.assertEqual(source_calls[1][:4], ("diff", "--name-status", "HEAD~1", "HEAD"))

    @patch("llm_git_utils.git.sources.run_git")
    @patch.object(df, "run_git")
    def test_main_exclude_pathspecs(self, mock_run_git: MagicMock, mock_sources_run_git: MagicMock) -> None:
        mock_run_git.side_effect = [
            "true\n",
            "abc\n",
        ]
        mock_sources_run_git.side_effect = ["", ""]
        buf = io.StringIO()
        with patch.object(df.sys, "stdout", buf):
            df.main(["-n", "1", "--exclude", "*.lock", "dist/**"])
        diff_call = mock_sources_run_git.call_args_list[0]
        self.assertIn(":(exclude)*.lock", diff_call.args)
        self.assertIn(":(exclude)dist/**", diff_call.args)


if __name__ == "__main__":
    unittest.main()
