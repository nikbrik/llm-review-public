"""Контракт review-входа: raw_diff.md, surrounding_context.md, excludes, mapper paths."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

_scripts_dir = _BUNDLE_ROOT / "scripts"
if str(_scripts_dir) not in sys.path:
    sys.path.insert(0, str(_scripts_dir))

from llm_git_utils.git.diff_format import (
    CommitInfo,
    ContextFile,
    FileChange,
    enrich_statuses,
    parse_diff,
)
from llm_git_utils.run.input import (
    LINE_MARKERS,
    RAW_DIFF_JSON_FILENAME,
    RAW_DIFF_MD_FILENAME,
    SURROUNDING_CONTEXT_FILENAME,
    build_raw_diff_content,
    build_surrounding_context_content,
    is_excluded_context_path,
    validate_raw_diff_markers,
    write_review_input,
)
from prompt_templates import PromptRegistry, render_agent_prompt
from prompt_templates import normalize_run_dir


class TestRawDiffContract(unittest.TestCase):
    def setUp(self):
        fixture = _REPO_ROOT / "tests" / "fixtures" / "review_input" / "sample_unified.diff"
        self.files = parse_diff(fixture.read_text(encoding="utf-8"), max_lines_per_file=1000)
        self.commits = [
            CommitInfo(
                full_hash="a" * 40,
                short_hash="abc1234",
                author="Dev",
                subject="feat: order flow",
                date="2025-01-01 12:00:00 +0000",
            ),
        ]

    def test_snapshot_markers_and_file_header(self):
        content = build_raw_diff_content(self.commits, self.files)
        self.assertEqual(validate_raw_diff_markers(content), [])
        for marker in LINE_MARKERS:
            self.assertIn(marker, content)
        self.assertIn("### Файл: `src/OrderService.kt`", content)
        self.assertIn("язык: Kotlin", content)
        self.assertIn("Всего файлов: 1", content)
        self.assertIn("Всего коммитов: 1", content)

    def test_added_deleted_renamed_status_labels(self):
        added_diff = """diff --git a/new.py b/new.py
new file mode 100644
--- /dev/null
+++ b/new.py
@@ -0,0 +1 @@
+x
"""
        deleted_diff = """diff --git a/old.py b/old.py
deleted file mode 100644
--- a/old.py
+++ /dev/null
@@ -1 +0,0 @@
-x
"""
        added = parse_diff(added_diff, 1000)[0]
        deleted = parse_diff(deleted_diff, 1000)[0]
        text = build_raw_diff_content([], [added, deleted])
        self.assertIn("ДОБАВЛЕН", text)
        self.assertIn("УДАЛЁН", text)


class TestSurroundingContextContract(unittest.TestCase):
    def test_context_section_format(self):
        ctx = [
            ContextFile(
                path="domain/Order.kt",
                language="Kotlin",
                content="class Order { val id: String }",
                referenced_names=["Order"],
            ),
        ]
        content = build_surrounding_context_content(ctx)
        self.assertIn("# Контекст: используемые модели и классы", content)
        self.assertIn("## Файл: `domain/Order.kt`", content)
        self.assertIn("`Order`", content)
        self.assertIn("class Order", content)


class TestContextPathExcludes(unittest.TestCase):
    def test_sensitive_and_generated_paths(self):
        self.assertTrue(is_excluded_context_path(".env"))
        self.assertTrue(is_excluded_context_path("secrets/prod.pem"))
        self.assertTrue(is_excluded_context_path("app/src/test/kotlin/FooTest.kt"))
        self.assertTrue(is_excluded_context_path("pkg/__mocks__/api.ts"))
        self.assertTrue(is_excluded_context_path("yarn.lock"))

    def test_normal_sources_allowed(self):
        self.assertFalse(is_excluded_context_path("src/main/kotlin/Order.kt"))
        self.assertFalse(is_excluded_context_path("domain/Order.kt"))

    @patch("llm_git_utils.context.grep.subprocess.run")
    @patch("llm_git_utils.context.grep._read_file_from_git")
    @patch("llm_git_utils.context.grep.detect_git_grep_mode")
    def test_grep_skips_excluded_paths(
        self,
        mock_mode,
        mock_read,
        mock_run,
    ):
        from llm_git_utils.context.grep import collect_model_context
        import subprocess
        from unittest.mock import MagicMock

        mock_mode.return_value = ("-P", r"class {name}\b")

        def grep_side_effect(cmd, **kwargs):
            proc = MagicMock()
            proc.returncode = 0
            proc.stdout = ".env\nsrc/Good.kt\n"
            return proc

        mock_run.side_effect = grep_side_effect

        def read_side_effect(path, max_lines):
            if path == "app/Foo.kt":
                return "import com.shop.Order\n"
            if path == "src/Good.kt":
                return "class Order {}\n"
            return None

        mock_read.side_effect = read_side_effect

        files = [FileChange(path="app/Foo.kt", status="MODIFIED")]
        ctx = collect_model_context(files, max_files=5, max_file_lines=200)
        paths = {c.path for c in ctx}
        self.assertNotIn(".env", paths)
        if paths:
            self.assertIn("src/Good.kt", paths)


class TestWriteReviewInput(unittest.TestCase):
    def test_writes_artifacts_under_input(self):
        commits = [
            CommitInfo("b" * 40, "bbb1111", "A", "subj", "2025-01-01"),
        ]
        files = [FileChange(path="x.py", status="MODIFIED", language="Python")]
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            written = write_review_input(run, commits, files, [])
            self.assertEqual(written["raw_diff"].name, RAW_DIFF_JSON_FILENAME)
            self.assertTrue((run / "input" / RAW_DIFF_JSON_FILENAME).exists())
            meta = json.loads((run / "input" / "review_input_meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["files_count"], 1)
            self.assertEqual(meta["files"][0]["path"], "x.py")

    def test_prepare_mapper_input_integration(self):
        from git_review_prompt import _prepare_mapper_input

        commits = [
            CommitInfo("c" * 40, "ccc2222", "B", "fix", "2025-02-01"),
        ]
        files = [FileChange(path="a.kt", status="ADDED", language="Kotlin")]
        ctx = [
            ContextFile(path="b.kt", language="Kotlin", content="class B", referenced_names=["B"]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            _prepare_mapper_input(run, commits, files, ctx)
            self.assertTrue((run / "input" / RAW_DIFF_JSON_FILENAME).exists())
            self.assertTrue((run / "input" / SURROUNDING_CONTEXT_FILENAME).exists())


class TestMapperPromptReferencesArtifacts(unittest.TestCase):
    def test_rendered_mapper_mentions_input_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = normalize_run_dir(Path(tmp))
            (run / "input").mkdir(parents=True)
            (run / "input" / RAW_DIFF_JSON_FILENAME).write_text('{"schema_version":"1","commits":[],"files":[]}\n', encoding="utf-8")
            (run / "input" / SURROUNDING_CONTEXT_FILENAME).write_text("# stub\n", encoding="utf-8")
            rendered = render_agent_prompt("mapper", run, registry=PromptRegistry())
            self.assertIn("raw_diff.json", rendered)
            self.assertIn("surrounding_context.md", rendered)
            self.assertIn(str(run / "input" / RAW_DIFF_JSON_FILENAME), rendered)


if __name__ == "__main__":
    unittest.main()
