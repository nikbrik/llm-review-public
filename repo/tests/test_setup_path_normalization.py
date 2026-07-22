"""Regression tests: run directory vs input directory (PRIORITY_C_08)."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from git_review_prompt import (  # noqa: E402
    CommitInfo,
    FileChange,
    _prepare_mapper_input,
    build_parser,
)
from prompt_templates import resolve_review_output_paths  # noqa: E402


class TestResolveReviewOutputPaths(unittest.TestCase):
    def test_run_dir_at_repo_root_normalized_to_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                root, inp = resolve_review_output_paths(
                    run_dir="run_20260523_125700",
                )
                expected = Path(tmp) / "artifacts" / "review_20260523_125700"
                self.assertEqual(root, expected.resolve())
                self.assertEqual(inp, expected.resolve() / "input")
            finally:
                os.chdir(old_cwd)

    def test_run_dir_creates_input_subdir(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            run.mkdir()
            root, inp = resolve_review_output_paths(run_dir=str(run))
            self.assertEqual(root, run.resolve())
            self.assertEqual(inp, run.resolve() / "input")

    def test_output_ending_with_input_normalizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            inp = run / "input"
            inp.mkdir(parents=True)
            root, resolved_inp = resolve_review_output_paths(output=str(inp))
            self.assertEqual(root, run.resolve())
            self.assertEqual(resolved_inp, inp.resolve())

    def test_explicit_input_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            custom = run / "custom_in"
            custom.mkdir(parents=True)
            root, inp = resolve_review_output_paths(
                run_dir=str(run),
                input_dir=str(custom),
            )
            self.assertEqual(root, run.resolve())
            self.assertEqual(inp, custom.resolve())


class TestSetupPathNoDoubleInput(unittest.TestCase):
    def test_mapper_with_run_dir_writes_single_input_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            run.mkdir()
            commits = [
                CommitInfo("a" * 40, "abc1234", "Alice", "fix", "2025-01-01 +0000"),
            ]
            files = [
                FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=1, lines_removed=0),
            ]
            _prepare_mapper_input(run, commits, files, None)
            raw = run / "input" / "raw_diff.json"
            self.assertTrue(raw.is_file(), raw)
            nested = run / "input" / "input"
            self.assertFalse(nested.exists(), "must not create input/input")

    def test_mapper_with_o_pointing_to_input_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            inp = run / "input"
            inp.mkdir(parents=True)
            commits = [
                CommitInfo("a" * 40, "abc1234", "Alice", "fix", "2025-01-01 +0000"),
            ]
            files = [
                FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=1, lines_removed=0),
            ]
            _prepare_mapper_input(inp, commits, files, None)
            self.assertTrue((run / "input" / "raw_diff.json").is_file())
            self.assertFalse((run / "input" / "input").exists())

    def test_explicit_input_dir_writes_flat(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run_test"
            custom = run / "custom_in"
            custom.mkdir(parents=True)
            commits = [
                CommitInfo("a" * 40, "abc1234", "Alice", "fix", "2025-01-01 +0000"),
            ]
            files = [
                FileChange(path="src/Foo.kt", status="MODIFIED", lines_added=1, lines_removed=0),
            ]
            _prepare_mapper_input(run, commits, files, None, input_dir=custom)
            self.assertTrue((custom / "raw_diff.json").is_file())
            self.assertFalse((custom / "input").exists())


class TestBuildParserPathFlags(unittest.TestCase):
    def test_run_dir_and_input_dir_in_help(self):
        parser = build_parser()
        self.assertIsNotNone(parser._option_string_actions.get("--run-dir"))
        self.assertIsNotNone(parser._option_string_actions.get("--input-dir"))


if __name__ == "__main__":
    unittest.main()
