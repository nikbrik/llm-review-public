"""Тесты CX2: tree-sitter context index (optional extras)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

try:
    import tree_sitter_kotlin  # noqa: F401
    from tree_sitter import Language  # noqa: F401

    _HAS_TREE_SITTER = True
except ImportError:
    _HAS_TREE_SITTER = False

from llm_git_utils.context.grep import _effective_context_engine, collect_model_context
from llm_git_utils.context.index_tree_sitter import (
    TreeSitterSymbolIndex,
    build_tree_sitter_index,
    tree_sitter_available,
)
from llm_git_utils.git.diff_format import FileChange

_FIXTURE_KT = _WORKSPACE_ROOT / "repo/tests/fixtures/context_index/UserRepo.kt"


@unittest.skipUnless(_HAS_TREE_SITTER, "pip install tree-sitter tree-sitter-kotlin")
class TestTreeSitterKotlinIndex(unittest.TestCase):
    @patch("llm_git_utils.context.index_tree_sitter._read_file_from_git")
    def test_resolve_definitions_from_fixture(self, mock_read: MagicMock):
        rel = "repo/tests/fixtures/context_index/UserRepo.kt"
        content = _FIXTURE_KT.read_text(encoding="utf-8")
        mock_read.return_value = content
        index = TreeSitterSymbolIndex(repo_root=_WORKSPACE_ROOT, head="test")
        index.build([rel])
        resolved = index.resolve_definitions(
            {"UserRepository", "UserGateway", "UserFactory", "UserId"},
        )
        self.assertIn("UserRepository", resolved)
        self.assertTrue(resolved["UserRepository"].endswith("UserRepo.kt"))

    @patch("llm_git_utils.context.index_tree_sitter._read_file_from_git")
    def test_resolve_references_finds_usage_line(self, mock_read: MagicMock):
        content = "class Foo { fun use(repo: UserRepository) {} }\n"
        path = "app/Usage.kt"
        mock_read.return_value = content
        index = TreeSitterSymbolIndex(repo_root=_WORKSPACE_ROOT, head="test")
        index.build([path])
        refs = index.resolve_references("UserRepository", skip_files=set(), limit=5)
        self.assertEqual(len(refs), 1)
        self.assertIn("UserRepository", refs[0].line_hint)


class TestEngineDispatch(unittest.TestCase):
    @patch("llm_git_utils.context.index_tree_sitter.tree_sitter_available", return_value=False)
    def test_auto_falls_back_to_grep_when_no_extras(self, _mock_ts: MagicMock):
        self.assertEqual(_effective_context_engine("auto"), "grep")

    @patch("llm_git_utils.context.index_tree_sitter.tree_sitter_available", return_value=True)
    def test_auto_uses_tree_sitter_when_available(self, _mock_ts: MagicMock):
        self.assertEqual(_effective_context_engine("auto"), "tree-sitter")

    @patch("llm_git_utils.context.grep.find_class_definitions_batched")
    @patch("llm_git_utils.context.grep._extract_imports_from_changed_files", return_value={"Order"})
    @patch("llm_git_utils.context.grep._effective_context_engine", return_value="grep")
    @patch("llm_git_utils.context.grep.load_symbol_cache")
    @patch("llm_git_utils.context.grep.git_head", return_value="")
    @patch("llm_git_utils.context.grep._read_file_from_git")
    @patch("llm_git_utils.context.grep.detect_git_grep_mode", return_value=("-P", r"class {name}\b"))
    def test_engine_auto_fallback_uses_grep_path(
        self,
        _mode: MagicMock,
        _read: MagicMock,
        _head: MagicMock,
        _load: MagicMock,
        _eff: MagicMock,
        _imports: MagicMock,
        mock_batched: MagicMock,
    ):
        mock_batched.return_value = {"domain/Order.kt": ["Order"]}
        _read.return_value = "class Order {}\n"
        files = [FileChange(path="app/Foo.kt", status="MODIFIED")]
        ctx = collect_model_context(files, context_engine="auto")
        self.assertEqual(len(ctx), 1)
        mock_batched.assert_called()


if __name__ == "__main__":
    unittest.main()
