"""Unit-тесты для llm_git_utils.context.grep."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.context.grep import (
    GREP_BATCH_SIZE,
    ContextSearchStats,
    _anchor_platform_from_paths,
    _content_from_hunks,
    _extract_import_hints_from_content,
    _extract_imports_from_changed_files,
    _extract_kmp_types_from_content,
    _extract_visible_types_from_content,
    _infer_search_pathspecs,
    _score_kmp_context_path,
    collect_model_context,
    detect_git_grep_mode,
    find_class_definitions,
    find_class_definitions_batched,
)
from llm_git_utils.git.diff_format import DiffHunk, DiffLine, FileChange


def _proc(rc: int, stdout: str = "") -> subprocess.CompletedProcess:
    return MagicMock(returncode=rc, stdout=stdout, stderr="")


class TestDetectGitGrepMode(unittest.TestCase):
    @patch("llm_git_utils.context.grep.subprocess.run")
    def test_prefers_perl_when_supported(self, mock_run: MagicMock):
        mock_run.return_value = _proc(0)
        flag, tmpl = detect_git_grep_mode()
        self.assertEqual(flag, "-P")
        self.assertIn("{name}", tmpl)

    @patch("llm_git_utils.context.grep.subprocess.run")
    def test_falls_back_to_posix(self, mock_run: MagicMock):
        mock_run.return_value = _proc(2)
        flag, tmpl = detect_git_grep_mode()
        self.assertEqual(flag, "-E")
        self.assertIn("{name}", tmpl)


class TestFindClassDefinitions(unittest.TestCase):
    @patch("llm_git_utils.context.grep.subprocess.run")
    def test_skips_paths_in_skip_files(self, mock_run: MagicMock):
        mock_run.return_value = _proc(0, "skip/me.kt\n")
        out = find_class_definitions(
            {"Foo"},
            {"skip/me.kt"},
            "-P",
            r"^\s*class {name}\b",
        )
        self.assertEqual(out, {})


class TestDiffHunkExtraction(unittest.TestCase):
    def test_content_from_hunks_joins_lines(self):
        fc = FileChange(
            path="app/Foo.kt",
            status="MODIFIED",
            hunks=[
                DiffHunk(
                    lines=[
                        DiffLine(type="added", content="import com.shop.NewOrder"),
                        DiffLine(type="context", content="class Foo {}"),
                    ],
                ),
            ],
        )
        text = _content_from_hunks(fc)
        self.assertIn("NewOrder", text)
        self.assertIn("class Foo", text)

    @patch("llm_git_utils.context.grep._read_file_from_git", return_value=None)
    def test_extract_imports_falls_back_to_diff_hunks(self, _mock_read):
        fc = FileChange(
            path="app/Huge.kt",
            status="MODIFIED",
            hunks=[
                DiffHunk(
                    lines=[
                        DiffLine(
                            type="added",
                            content="import com.shop.domain.BigOrder",
                        ),
                    ],
                ),
            ],
        )
        names = _extract_imports_from_changed_files([fc])
        self.assertIn("BigOrder", names)


class TestCollectModelContext(unittest.TestCase):
    @patch("llm_git_utils.context.grep._read_file_from_git")
    @patch("llm_git_utils.context.grep.find_class_definitions_batched")
    @patch("llm_git_utils.context.grep.detect_git_grep_mode")
    def test_happy_path_two_passes(
        self,
        mock_mode: MagicMock,
        mock_find: MagicMock,
        mock_read: MagicMock,
    ):
        mock_mode.return_value = ("-P", r"class {name}\b")

        def find_side_effect(names, skip, flag, tmpl, **kwargs):
            if "Order" in names:
                return {"domain/Order.kt": ["Order"]}
            if "OrderItem" in names:
                return {"domain/Item.kt": ["OrderItem"]}
            return {}

        mock_find.side_effect = find_side_effect

        def read_side_effect(path: str, max_lines: int):
            if path == "app/Foo.kt":
                return "import com.shop.domain.Order\nclass Foo {}\n"
            if path == "domain/Order.kt":
                return "class Order { val items: List<OrderItem> }\n"
            if path == "domain/Item.kt":
                return "class OrderItem {}\n"
            return None

        mock_read.side_effect = read_side_effect

        files = [
            FileChange(path="app/Foo.kt", status="MODIFIED"),
        ]
        ctx = collect_model_context(
            files,
            max_files=10,
            max_file_lines=200,
            use_cache=False,
        )
        self.assertGreaterEqual(len(ctx), 1)
        paths = {c.path for c in ctx}
        self.assertIn("domain/Order.kt", paths)


class TestSwiftContextHeuristics(unittest.TestCase):
    def test_swift_imports_skip_apple_modules(self):
        content = "import UIKit\nimport Foundation\nimport ShopDomain\n"
        names = _extract_visible_types_from_content(content)
        self.assertNotIn("UIKit", names)
        self.assertNotIn("Foundation", names)
        self.assertIn("ShopDomain", names)

    def test_swift_typed_import_and_annotations(self):
        content = (
            "import struct ShopDomain.OrderItem\n"
            "protocol CheckoutRouting: AnyObject {}\n"
            "actor CheckoutStore {}\n"
            "extension CheckoutViewController: CheckoutRouting {}\n"
            "final class CheckoutViewController: UIViewController {\n"
            "  @Published private var state: ViewState<OrderItem>?\n"
            "  private let repo: OrderRepository\n"
            "  func load() -> [OrderItem] { }\n"
            "}\n"
        )
        names = _extract_visible_types_from_content(content)
        self.assertIn("OrderItem", names)
        self.assertIn("OrderRepository", names)
        self.assertIn("ViewState", names)
        self.assertIn("CheckoutRouting", names)
        self.assertNotIn("UIViewController", names)

    @patch("llm_git_utils.context.grep._read_file_from_git")
    @patch("llm_git_utils.context.grep.find_class_definitions_batched")
    @patch("llm_git_utils.context.grep.detect_git_grep_mode")
    def test_collect_model_context_swift_fixture(
        self,
        mock_mode: MagicMock,
        mock_find: MagicMock,
        mock_read: MagicMock,
    ):
        mock_mode.return_value = ("-P", r"(class|struct) {name}\b")

        def find_side_effect(names, skip, flag, tmpl, **kwargs):
            if "OrderRepository" in names:
                return {"Domain/OrderRepository.swift": ["OrderRepository"]}
            if "OrderItem" in names:
                return {"Domain/OrderItem.swift": ["OrderItem"]}
            return {}

        mock_find.side_effect = find_side_effect

        def read_side_effect(path: str, max_lines: int):
            if path == "Features/CheckoutViewController.swift":
                return (
                    "import UIKit\n"
                    "final class CheckoutViewController: UIViewController {\n"
                    "  private let repo: OrderRepository\n"
                    "}\n"
                )
            if path == "Domain/OrderRepository.swift":
                return "final class OrderRepository {\n  func load() -> [OrderItem] {}\n}\n"
            if path == "Domain/OrderItem.swift":
                return "struct OrderItem: Identifiable { let id: UUID }\n"
            return None

        mock_read.side_effect = read_side_effect

        files = [FileChange(path="Features/CheckoutViewController.swift", status="MODIFIED")]
        ctx = collect_model_context(
            files,
            max_files=10,
            max_file_lines=200,
            use_cache=False,
        )
        paths = {c.path for c in ctx}
        self.assertIn("Domain/OrderRepository.swift", paths)


class TestKmpContextHeuristics(unittest.TestCase):
    def test_expect_actual_and_typealias_extraction(self):
        content = (
            "expect class OrderRepository\n"
            "expect fun createOrderRepository(): OrderRepository\n"
            "actual class IosOrderRepository : OrderRepository\n"
            "typealias PlatformOrder = Order\n"
        )
        names = _extract_kmp_types_from_content(content)
        self.assertIn("OrderRepository", names)
        self.assertIn("IosOrderRepository", names)
        self.assertIn("PlatformOrder", names)

    def test_anchor_platform_from_ios_main_path(self):
        platform = _anchor_platform_from_paths(
            {"shared/src/iosMain/kotlin/com/app/IosRepo.kt"},
        )
        self.assertEqual(platform, "ios")

    def test_score_prefers_common_main_for_ios_anchor(self):
        common = "shared/src/commonMain/kotlin/com/app/OrderRepository.kt"
        ios = "shared/src/iosMain/kotlin/com/app/IosOrderRepository.kt"
        android = "shared/src/androidMain/kotlin/com/app/AndroidOrderRepository.kt"
        self.assertLess(
            _score_kmp_context_path(common, "ios"),
            _score_kmp_context_path(ios, "ios"),
        )
        self.assertLess(
            _score_kmp_context_path(common, "ios"),
            _score_kmp_context_path(android, "ios"),
        )

    @patch("llm_git_utils.context.grep.subprocess.run")
    def test_find_class_definitions_prefers_common_main(self, mock_run: MagicMock):
        mock_run.return_value = _proc(
            0,
            "shared/src/androidMain/kotlin/OrderRepository.kt\n"
            "shared/src/commonMain/kotlin/OrderRepository.kt\n"
            "shared/src/iosMain/kotlin/IosOrderRepository.kt\n",
        )
        out = find_class_definitions(
            {"OrderRepository"},
            {"shared/src/iosMain/kotlin/IosOrderRepository.kt"},
            "-P",
            r"class {name}\b",
            anchor_paths={"shared/src/iosMain/kotlin/IosOrderRepository.kt"},
        )
        self.assertEqual(len(out), 1)
        self.assertIn("commonMain", next(iter(out.keys())))

    @patch("llm_git_utils.context.grep._read_file_from_git")
    @patch("llm_git_utils.context.grep.find_class_definitions_batched")
    @patch("llm_git_utils.context.grep.detect_git_grep_mode")
    def test_collect_model_context_kmp_ios_actual(
        self,
        mock_mode: MagicMock,
        mock_find: MagicMock,
        mock_read: MagicMock,
    ):
        mock_mode.return_value = ("-P", r"(expect|actual)\s+class {name}\b")

        def find_side_effect(names, skip, flag, tmpl, **kwargs):
            if "OrderRepository" in names:
                return {
                    "shared/src/commonMain/kotlin/OrderRepository.kt": ["OrderRepository"],
                }
            return {}

        mock_find.side_effect = find_side_effect

        def read_side_effect(path: str, max_lines: int):
            if path == "shared/src/iosMain/kotlin/IosOrderRepository.kt":
                return (
                    "import platform.Foundation.NSObject\n"
                    "actual class IosOrderRepository : OrderRepository {\n"
                    "  actual fun load(): List<Order> = emptyList()\n"
                    "}\n"
                )
            if path == "shared/src/commonMain/kotlin/OrderRepository.kt":
                return "expect class OrderRepository\n"
            return None

        mock_read.side_effect = read_side_effect

        files = [
            FileChange(
                path="shared/src/iosMain/kotlin/IosOrderRepository.kt",
                status="MODIFIED",
            ),
        ]
        ctx = collect_model_context(
            files,
            max_files=10,
            max_file_lines=200,
            use_cache=False,
        )
        paths = {c.path for c in ctx}
        self.assertIn("shared/src/commonMain/kotlin/OrderRepository.kt", paths)
        mock_find.assert_called()
        for call in mock_find.call_args_list:
            self.assertEqual(
                call.kwargs.get("anchor_paths"),
                {"shared/src/iosMain/kotlin/IosOrderRepository.kt"},
            )


class TestPathScoping(unittest.TestCase):
    def test_import_hint_skips_empty_class_segment(self):
        hints = _extract_import_hints_from_content(
            "import com.example.feature.\n"
            "import com.example.feature.User\n",
        )
        self.assertEqual(hints, {"User": {"com/example/feature", "example/feature"}})

    def test_import_hint_builds_feature_pathspec(self):
        hints = _extract_import_hints_from_content(
            "import com.example.feature.User\n",
        )
        self.assertIn("User", hints)
        specs = _infer_search_pathspecs({"User"}, set(), hints)
        self.assertIsNotNone(specs)
        assert specs is not None
        self.assertTrue(any("feature" in spec for spec in specs))

    @patch("llm_git_utils.context.grep.match_names_in_hits")
    @patch("llm_git_utils.context.grep.run_search_list_files")
    def test_scoped_empty_triggers_full_repo_fallback(
        self,
        mock_list: MagicMock,
        mock_match: MagicMock,
    ):
        full_search_calls = {"count": 0}

        def list_side_effect(pattern, *, pathspecs=None, **kwargs):
            if pathspecs:
                return ["domain/User.kt"], "rg", True
            full_search_calls["count"] += 1
            return ["domain/User.kt"], "rg", True

        def match_side_effect(chunk, hit_files, pattern_template, grep_flag, **kwargs):
            if full_search_calls["count"] == 0:
                return {}
            return {"User": ["domain/User.kt"]}

        mock_list.side_effect = list_side_effect
        mock_match.side_effect = match_side_effect
        stats = ContextSearchStats()
        out = find_class_definitions_batched(
            {"User"},
            set(),
            "-P",
            r"class {name}\b",
            pathspecs=["**/feature/**"],
            stats=stats,
        )
        self.assertEqual(out, {"domain/User.kt": ["User"]})
        self.assertEqual(stats.fallback_full_batches, 1)


class TestBatchedSearch(unittest.TestCase):
    @patch("llm_git_utils.context.grep._search_chunk")
    def test_batch_count_for_many_names(self, mock_chunk: MagicMock):
        mock_chunk.return_value = {}
        names = {f"Type{i}" for i in range(80)}
        find_class_definitions_batched(names, set(), "-P", r"class {name}\b")
        expected_batches = (80 + GREP_BATCH_SIZE - 1) // GREP_BATCH_SIZE
        self.assertEqual(mock_chunk.call_count, expected_batches)


class TestSymbolCache(unittest.TestCase):
    @patch("llm_git_utils.context.grep.find_class_definitions_batched")
    @patch("llm_git_utils.context.grep._read_file_from_git")
    @patch("llm_git_utils.context.grep.detect_git_grep_mode")
    @patch("llm_git_utils.context.grep.save_symbol_cache")
    @patch("llm_git_utils.context.grep.load_symbol_cache")
    @patch("llm_git_utils.context.grep.git_head")
    def test_second_call_uses_cache_without_grep(
        self,
        mock_head: MagicMock,
        mock_load: MagicMock,
        mock_save: MagicMock,
        mock_mode: MagicMock,
        mock_read: MagicMock,
        mock_find: MagicMock,
    ):
        from llm_git_utils.context.cache import SymbolIndexCache

        mock_head.return_value = "abc123"
        mock_mode.return_value = ("-P", r"class {name}\b")
        cache = SymbolIndexCache(
            head="abc123",
            entries={"Order": "domain/Order.kt"},
        )
        mock_load.return_value = cache

        def read_side_effect(path: str, max_lines: int):
            if path == "app/Foo.kt":
                return "import com.shop.Order\n"
            if path == "domain/Order.kt":
                return "class Order {}\n"
            return None

        mock_read.side_effect = read_side_effect
        files = [FileChange(path="app/Foo.kt", status="MODIFIED")]

        ctx = collect_model_context(files, use_cache=True)
        self.assertEqual(len(ctx), 1)
        mock_find.assert_not_called()

        mock_find.reset_mock()
        ctx2 = collect_model_context(files, use_cache=True)
        self.assertEqual(len(ctx2), 1)
        mock_find.assert_not_called()


if __name__ == "__main__":
    unittest.main()
