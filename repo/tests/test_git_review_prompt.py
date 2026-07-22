"""Unit-тесты для git_review_prompt (актуальный API)."""

import os
import sys
import tempfile
import unittest
import argparse
from pathlib import Path
from unittest.mock import ANY, Mock, patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from git_review_prompt import (
    CommitInfo,
    FileChange,
    GitError,
    SPLIT_PART_FILENAMES,
    _is_nontrivial_review_scope,
    _log_review_scope,
    _monolithic_run_config_dir,
    _parse_commit_hashes,
    SINGLE_REVIEW_RESULT_FILE,
    _default_review_prompt_output,
    _is_review_run_directory_name,
    _render_single_mode_execution_footer,
    _render_scope_execution_hints,
    _build_source,
    _select_preset,
    build_parser,
    build_prompt_parts,
    format_prompt,
    main,
    resolve_single_output_path,
    write_split_prompt,
)
from prompt_templates import set_preset
from llm_git_utils.git.sources import BaseBranchResolution, CountSource, HashesSource


class TestParseCommitHashes(unittest.TestCase):
    def test_space_separated(self):
        self.assertEqual(_parse_commit_hashes(["abc123", "def456"]), ["abc123", "def456"])

    def test_comma_separated(self):
        self.assertEqual(_parse_commit_hashes(["abc123,def456"]), ["abc123", "def456"])

    def test_mixed(self):
        self.assertEqual(_parse_commit_hashes(["abc123 def456", "aa11"]), ["abc123", "def456", "aa11"])


class TestBuildParser(unittest.TestCase):
    def test_collect_context_boolean_optional(self):
        parser = build_parser()
        args = parser.parse_args(["--no-collect-context"])
        self.assertFalse(args.collect_context)
        args = parser.parse_args(["--collect-context"])
        self.assertTrue(args.collect_context)

    @patch("git_review_prompt.run_git")
    def test_build_source_reports_friendly_error_on_short_history(self, mock_run_git):
        mock_run_git.side_effect = GitError(("rev-parse", "HEAD~100"), 128, "fatal")
        args = argparse.Namespace(commits=100, commit_hashes=None)
        with self.assertRaises(GitError) as ctx:
            _build_source(args)
        self.assertIn("Недостаточно коммитов в истории", ctx.exception.stderr)

    def test_preset_argument(self):
        parser = build_parser()
        args = parser.parse_args(["--preset", "extreme"])
        self.assertEqual(args.preset, "extreme")
        args = parser.parse_args(["-p", "easy"])
        self.assertEqual(args.preset, "easy")

    def test_base_and_fork_point_arguments(self):
        parser = build_parser()
        args = parser.parse_args(["--base", "origin/main", "--fork-point", "abc123def"])
        self.assertEqual(args.base, "origin/main")
        self.assertEqual(args.fork_point, "abc123def")


class TestSelectPreset(unittest.TestCase):
    @patch("git_review_prompt.list_presets", return_value=[])
    def test_empty_dir_raises(self, _mock_list_presets):
        with self.assertRaises(GitError) as ctx:
            _select_preset(None)
        self.assertIn("Не найдены шаблоны пресетов", ctx.exception.stderr)

    @patch("git_review_prompt.list_presets", return_value=["onlyone"])
    def test_single_preset_default(self, _mock_list_presets):
        self.assertEqual(_select_preset(None), "onlyone")

    @patch("git_review_prompt.list_presets", return_value=["debate", "easy", "deep"])
    def test_default_uses_first_listed_preset(self, _mock_list_presets):
        self.assertEqual(_select_preset(None), "debate")

    @patch("git_review_prompt.list_presets", return_value=["debate", "easy", "deep"])
    def test_cli_valid(self, _mock_list_presets):
        self.assertEqual(_select_preset("easy"), "easy")

    @patch("git_review_prompt.list_presets", return_value=["debate", "deep"])
    def test_cli_uses_active_file_names_only(self, _mock_list_presets):
        with self.assertRaises(GitError):
            _select_preset("prompt")

    @patch("git_review_prompt.list_presets", return_value=["debate", "attack", "deep"])
    def test_cli_removed_name_is_not_aliased(self, _mock_list_presets):
        with self.assertRaises(GitError):
            _select_preset("adversarial")

    @patch("git_review_prompt.list_presets", return_value=["debate", "easy"])
    def test_cli_invalid_raises(self, _mock_list_presets):
        with self.assertRaises(GitError) as ctx:
            _select_preset("missing")
        self.assertIn("Неизвестный пресет", ctx.exception.stderr)
        self.assertIn("debate", ctx.exception.stderr)


class TestLogReviewScope(unittest.TestCase):
    @patch("git_review_prompt.print_commit_review_line")
    @patch("git_review_prompt.print_detail")
    @patch("git_review_prompt.print_warn")
    def test_fork_mode_prints_base_and_commits(
        self, mock_warn, mock_detail, mock_commit_line,
    ):
        resolution = BaseBranchResolution(
            base_branch="origin/main",
            fork_point="deadbeef1234567890",
            confidence="high",
            method="upstream",
            warnings=("hint",),
        )
        commits = [
            CommitInfo("a" * 40, "abc1234", "Alice", "fix bug", "2025-01-01"),
            CommitInfo("b" * 40, "def5678", "Bob", "add feature", "2025-01-02"),
        ]
        source = HashesSource(["a" * 40, "b" * 40])

        _log_review_scope(resolution, source, commits)

        self.assertGreaterEqual(mock_detail.call_count, 2)
        base_msg = mock_detail.call_args_list[0].args[0]
        self.assertIn("origin/main", base_msg)
        self.assertIn("deadbeef1234", base_msg)
        self.assertIn("high", base_msg)
        mock_warn.assert_called_once_with("hint")
        self.assertEqual(mock_commit_line.call_count, 2)
        mock_commit_line.assert_any_call("abc1234", "fix bug")
        mock_commit_line.assert_any_call("def5678", "add feature")

    @patch("git_review_prompt.print_commit_review_line")
    @patch("git_review_prompt.print_detail")
    def test_count_mode_prints_range(self, mock_detail, mock_commit_line):
        commits = [CommitInfo("a" * 40, "abc1234", "Alice", "msg", "2025-01-01")]
        _log_review_scope(None, CountSource(3), commits)
        self.assertIn("последние 3 коммитов", mock_detail.call_args_list[0].args[0])
        mock_commit_line.assert_called_once_with("abc1234", "msg")


class TestFormatPrompt(unittest.TestCase):
    @patch("git_review_prompt.get_prompt")
    def test_contains_expected_sections(self, mock_get_prompt):
        mock_get_prompt.side_effect = lambda key: f"<{key}>"
        commits = [CommitInfo("a" * 40, "abc1234", "Alice", "fix bug", "2025-01-01 10:00:00 +0000")]
        files = [FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=2, lines_removed=1, language="Kotlin")]

        prompt = format_prompt(commits=commits, files=files, mode="aggregate")

        self.assertIn("ЗАПРОС НА РЕВЬЮ КОДА", prompt)
        self.assertIn("ОБЗОР ИЗМЕНЕНИЙ", prompt)
        self.assertIn("ДЕТАЛЬНЫЕ ИЗМЕНЕНИЯ", prompt)
        self.assertIn("src/Foo.kt", prompt)
        self.assertIn("fix bug", prompt)

    @patch("git_review_prompt.get_prompt")
    def test_format_prompt_includes_execution_footer(self, mock_get_prompt):
        mock_get_prompt.side_effect = lambda key: f"<{key}>"
        set_preset("debate")
        commits = [CommitInfo("a" * 40, "abc1234", "Alice", "fix bug", "2025-01-01 10:00:00 +0000")]
        files = [FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=2, lines_removed=1, language="Kotlin")]

        prompt = format_prompt(commits=commits, files=files, mode="aggregate")

        self.assertIn("ИНСТРУКЦИЯ ПО ВЫПОЛНЕНИЮ", prompt)
        self.assertIn("review_artifacts/", prompt)
        self.assertIn("phase4_debate.md", prompt)
        self.assertIn(SINGLE_REVIEW_RESULT_FILE, prompt)
        self.assertIn("каталоге этого ревью", prompt)

    def test_execution_footer_debate_has_five_phases(self):
        files = [
            FileChange(path=f"src/F{i}.kt", status="MODIFIED", lines_added=50, lines_removed=10)
            for i in range(3)
        ]
        text = "\n".join(_render_single_mode_execution_footer("debate", files=files))
        self.assertIn("phase1_expectations.md", text)
        self.assertIn("phase5_prioritization.md", text)
        self.assertIn("ТРИГГЕР ВЫПОЛНЕНИЯ", text)
        self.assertIn("Early exit запрещён", text)

    def test_execution_footer_inferrs_phase_artifacts_from_template(self):
        text = "\n".join(_render_single_mode_execution_footer("extreme"))
        self.assertIn("phase1_full_review.md", text)
        self.assertIn("phase2_findings.md", text)
        self.assertNotIn("phase4_debate.md", text)

    def test_nontrivial_scope_detection(self):
        trivial = [FileChange(path="a.kt", status="MODIFIED", lines_added=10, lines_removed=5)]
        self.assertFalse(_is_nontrivial_review_scope(trivial))
        nontrivial = [
            FileChange(path="a.kt", status="MODIFIED", lines_added=30, lines_removed=15),
            FileChange(path="b.kt", status="MODIFIED", lines_added=5, lines_removed=1),
        ]
        self.assertTrue(_is_nontrivial_review_scope(nontrivial))

    def test_scope_hints_in_manifest(self):
        files = [
            FileChange(path="a.kt", status="MODIFIED", lines_added=100, lines_removed=50),
            FileChange(path="b.kt", status="MODIFIED", lines_added=20, lines_removed=10),
        ]
        hints = "\n".join(_render_scope_execution_hints(files))
        self.assertIn("Early exit запрещён", hints)

    @patch("git_review_prompt.get_prompt")
    def test_split_footer_references_manifest(self, mock_get_prompt):
        mock_get_prompt.side_effect = lambda key: f"<{key}>"
        text = "\n".join(_render_single_mode_execution_footer("debate", split_phases=True))
        self.assertIn("manifest.md", text)
        self.assertIn("04_diff.md", text)


class TestSplitPromptOutput(unittest.TestCase):
    @patch("git_review_prompt.get_prompt")
    def test_build_prompt_parts_diff_not_in_instructions(self, mock_get_prompt):
        mock_get_prompt.side_effect = lambda key: f"<{key}>"
        commits = [CommitInfo("a" * 40, "abc1234", "Alice", "fix bug", "2025-01-01 10:00:00 +0000")]
        files = [FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=2, lines_removed=1, language="Kotlin")]

        parts = build_prompt_parts(
            commits=commits,
            files=files,
            mode="aggregate",
            split_phases=True,
            preset="expect",
        )

        self.assertIn("src/Foo.kt", parts["diff"])
        self.assertIn('"schema_version":"1"', parts["diff"])
        self.assertNotIn('"schema_version": "1"', parts["diff"])
        self.assertIn("```json", parts["diff"])
        self.assertIn("JSONException", parts["diff"])
        self.assertNotIn("input/raw_diff.json", parts["diff"])
        self.assertIn("Как читать structured JSON diff", parts["instructions"])
        self.assertIn("JSONException", parts["instructions"])
        self.assertNotIn("src/Foo.kt", parts["instructions"])
        self.assertIn("ИНСТРУКЦИЯ ПО ВЫПОЛНЕНИЮ", parts["instructions"])

    @patch("git_review_prompt.get_prompt")
    def test_build_prompt_parts_markdown_diff_format(self, mock_get_prompt):
        mock_get_prompt.side_effect = lambda key: f"<{key}>"
        commits = [CommitInfo("a" * 40, "abc1234", "Alice", "fix bug", "2025-01-01 10:00:00 +0000")]
        files = [FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=2, lines_removed=1, language="Kotlin")]

        parts = build_prompt_parts(
            commits=commits,
            files=files,
            mode="aggregate",
            diff_format="markdown",
            preset="expect",
        )

        self.assertIn("src/Foo.kt", parts["diff"])
        self.assertNotIn('"schema_version"', parts["diff"])

    @patch("git_review_prompt.get_prompt")
    def test_write_split_prompt_manifest_links_all_parts(self, mock_get_prompt):
        mock_get_prompt.side_effect = lambda key: f"<{key}>"
        commits = [CommitInfo("a" * 40, "abc1234", "Alice", "fix bug", "2025-01-01 10:00:00 +0000")]
        files = [FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=2, lines_removed=1, language="Kotlin")]
        parts = build_prompt_parts(commits=commits, files=files, mode="aggregate", preset="debate")

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "review_prompt_test"
            manifest = write_split_prompt(out_dir, parts, preset="debate", files=files)
            self.assertTrue(manifest.exists())
            manifest_text = manifest.read_text(encoding="utf-8")
            self.assertIn("Guard-правила выполнения", manifest_text)
            for key, filename in SPLIT_PART_FILENAMES.items():
                if key not in parts:
                    continue
                self.assertTrue((out_dir / filename).exists(), filename)
                self.assertIn(filename, manifest_text)

    def test_default_single_output_is_under_artifacts(self):
        path = _default_review_prompt_output(split_phases=True)
        self.assertTrue(path.startswith("artifacts/review_"))
        self.assertTrue(path.endswith("/"))
        monolithic = _default_review_prompt_output(split_phases=False)
        self.assertRegex(monolithic, r"^artifacts/review_\d{8}_\d{6}/prompt\.md$")

    def test_is_review_run_directory_name(self):
        self.assertTrue(_is_review_run_directory_name("review_20260523_125700"))
        self.assertFalse(_is_review_run_directory_name("review_prompt_20260523_125700"))

    def test_resolve_single_output_md_derives_directory(self):
        path = resolve_single_output_path("review_20260523_125700.md", split_phases=True)
        self.assertEqual(path.name, "review_20260523_125700")

    def test_resolve_single_output_at_cwd_root_goes_under_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                path = resolve_single_output_path(
                    "review_20260523_125700/",
                    split_phases=True,
                )
                self.assertEqual(
                    path,
                    (Path(tmp) / "artifacts" / "review_20260523_125700").resolve(),
                )
            finally:
                os.chdir(old_cwd)

    def test_resolve_old_run_stem_normalizes_to_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                path = resolve_single_output_path(
                    "run_20260523_125700/",
                    split_phases=True,
                )
                self.assertEqual(
                    path,
                    (Path(tmp) / "artifacts" / "review_20260523_125700").resolve(),
                )
            finally:
                os.chdir(old_cwd)

    def test_manifest_describes_run_directory_layout(self):
        files = [FileChange(path="a.kt", status="MODIFIED", lines_added=2, lines_removed=1)]
        parts = {"instructions": "x", "overview": "y", "diff": "z", "task": "t"}
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "review_20260523_125700"
            manifest = write_split_prompt(out_dir, parts, preset="expect", files=files)
            text = manifest.read_text(encoding="utf-8")
            self.assertIn("## Структура каталога", text)
            self.assertIn("review_artifacts/", text)
            self.assertIn(SINGLE_REVIEW_RESULT_FILE, text)
            self.assertIn("04_diff.md", text)
            self.assertNotIn("input/raw_diff.json", text)
            self.assertIn("meta/run_config.json", text)
            self.assertNotIn("корня git", text)

    def test_build_parser_split_phases_default_true(self):
        parser = build_parser()
        args = parser.parse_args([])
        self.assertTrue(args.split_phases)

    def test_build_parser_no_split_phases(self):
        parser = build_parser()
        args = parser.parse_args(["--no-split-phases"])
        self.assertFalse(args.split_phases)

    def test_monolithic_arbitrary_md_output_has_no_run_config_dir(self):
        self.assertIsNone(_monolithic_run_config_dir(Path("/tmp/review_prompt.md")))

    def test_monolithic_default_output_uses_review_run_dir(self):
        path = Path("/tmp/artifacts/review_20260523_125700/prompt.md")
        self.assertEqual(_monolithic_run_config_dir(path), path.parent)

    def test_build_parser_context_engine_flags(self):
        parser = build_parser()
        defaults = parser.parse_args([])
        self.assertEqual(defaults.context_engine, "auto")
        tree = parser.parse_args(["--context-engine", "tree-sitter"])
        self.assertEqual(tree.context_engine, "tree-sitter")
        self.assertFalse(defaults.no_context_cache)
        no_cache = parser.parse_args(["--no-context-cache"])
        self.assertTrue(no_cache.no_context_cache)


class TestMultiAgentIntegration(unittest.TestCase):
    """Production CLI is single-only; multi/light live in experiments."""

    def test_build_parser_rejects_step_argument(self):
        parser = build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["--step", "mapper"])

    def test_build_parser_rejects_mode_multi(self):
        parser = build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["--mode", "multi"])

    def test_build_parser_has_mode_single(self):
        """Парсер поддерживает --mode single (fallback)."""
        parser = build_parser()
        args = parser.parse_args(["--mode", "single"])
        self.assertEqual(args.mode, "single")

    def test_context_deps_flag_removed(self):
        parser = build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["--context-deps"])


class TestMainNegativeScenarios(unittest.TestCase):
    @patch("git_review_prompt.print_error")
    @patch("git_review_prompt.get_full_diff")
    @patch("git_review_prompt.get_name_status")
    @patch("git_review_prompt.get_commits")
    @patch("git_review_prompt._build_source")
    @patch("git_review_prompt.ensure_in_repo")
    @patch("git_review_prompt.build_parser")
    def test_main_fails_on_too_large_diff(
        self,
        mock_build_parser,
        _mock_ensure,
        mock_build_source,
        mock_get_commits,
        mock_get_name_status,
        mock_get_full_diff,
        mock_print_error,
    ):
        args = argparse.Namespace(
            commits=1,
            commit_hashes=None,
            collect_context=False,
            max_context_files=1,
            max_context_lines=10,
            max_lines=100,
            max_files=10,
            mode="aggregate",
            preset="debate",
            exclude=None,
            output="/tmp/unused.md",
            step=None,
            render_agent_prompt=None,
        )
        parser = Mock()
        parser.parse_args.return_value = args
        mock_build_parser.return_value = parser

        source = Mock()
        source.description.return_value = "desc"
        mock_build_source.return_value = (source, 1, None)
        mock_get_commits.return_value = [CommitInfo("a" * 40, "abc1234", "Alice", "msg", "2025-01-01")]
        mock_get_name_status.return_value = []
        mock_get_full_diff.return_value = "x" * (11 * 1024 * 1024)  # bigger than 10MB

        with self.assertRaises(SystemExit):
            main()
        self.assertTrue(mock_print_error.called)


if __name__ == "__main__":
    unittest.main()
