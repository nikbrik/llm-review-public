"""Tests for --context-deps MVP (PRIORITY_E3)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.context.deps import (
    build_context_dependencies_content,
    collect_context_dependencies,
    extract_defined_symbols,
)
from llm_git_utils.git.diff_format import FileChange


class TestContextDeps(unittest.TestCase):
    @patch("llm_git_utils.context.deps._read_content_for_extraction")
    def test_extract_defined_symbols_from_class(self, mock_read: MagicMock):
        mock_read.return_value = "class PremiumRouter {\n  fun route() {}\n}\n"
        files = [FileChange(path="PremiumRouter.kt", old_path=None, status="modified")]
        symbols = extract_defined_symbols(files)
        self.assertIn("PremiumRouter", symbols)

    def test_build_empty_dependencies_markdown(self):
        md = build_context_dependencies_content([])
        self.assertIn("Зависимости не найдены", md)

    @patch("llm_git_utils.context.deps.find_symbol_usages_batched")
    @patch("llm_git_utils.context.deps.extract_defined_symbols")
    def test_collect_returns_usages(self, mock_extract, mock_find):
        mock_extract.return_value = {"Foo"}
        mock_find.return_value = [
            MagicMock(symbol="Foo", filepath="Bar.kt", line_hint="L10: Foo()"),
        ]
        files = [FileChange(path="Foo.kt", old_path=None, status="modified")]
        usages = collect_context_dependencies(files, max_symbols=5)
        self.assertEqual(len(usages), 1)
        md = build_context_dependencies_content(usages)
        self.assertIn("## `Foo`", md)
        self.assertIn("Bar.kt", md)


if __name__ == "__main__":
    unittest.main()
