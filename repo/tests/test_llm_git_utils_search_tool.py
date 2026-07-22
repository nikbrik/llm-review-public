"""Unit-тесты для llm_git_utils.context.search."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.context.search import run_search_list_files


class TestSearchTool(unittest.TestCase):
    @patch("llm_git_utils.context.search.subprocess.run")
    @patch("llm_git_utils.context.search.ripgrep_available", return_value=True)
    def test_prefers_ripgrep(self, _mock_rg: MagicMock, mock_run: MagicMock):
        mock_run.return_value = MagicMock(returncode=0, stdout="src/Foo.kt\n", stderr="")
        paths, tool, ok = run_search_list_files(r"class Foo\b", grep_flag="-P")
        self.assertTrue(ok)
        self.assertEqual(tool, "rg")
        self.assertEqual(paths, ["src/Foo.kt"])
        self.assertEqual(mock_run.call_args[0][0][0], "rg")

    @patch("llm_git_utils.context.search.subprocess.run")
    @patch("llm_git_utils.context.search.ripgrep_available", return_value=False)
    def test_falls_back_to_git_grep(self, _mock_rg: MagicMock, mock_run: MagicMock):
        mock_run.return_value = MagicMock(returncode=0, stdout="src/Foo.kt\n", stderr="")
        paths, tool, ok = run_search_list_files(r"class Foo\b", grep_flag="-P", use_rg=False)
        self.assertTrue(ok)
        self.assertEqual(tool, "git-grep")
        self.assertEqual(paths, ["src/Foo.kt"])
        self.assertEqual(mock_run.call_args[0][0][0], "git")


if __name__ == "__main__":
    unittest.main()
