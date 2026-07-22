"""CLI parity for --mode multi: source flags → run_config (PRIORITY_C_09)."""

import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from git_review_prompt import (  # noqa: E402
    CommitInfo,
    FileChange,
    _run_pipeline_mode,
    _write_git_run_config,
    build_parser,
    main,
)
from llm_git_utils.run.state import build_cli_run_config_extra  # noqa: E402
from llm_git_utils.git.sources import CountSource, HashesSource  # noqa: E402


class TestBuildCliRunConfigExtra(unittest.TestCase):
    def test_count_source(self):
        args = argparse.Namespace(
            commits=3,
            commit_hashes=None,
            base=None,
            fork_point=None,
            exclude=["*.lock"],
            max_lines=100,
            max_files=50,
            collect_context=False,
            max_context_files=5,
            max_context_lines=200,
            mode="multi",
            step=None,
            preset=None,
            diff_format="json",
            run_dir=None,
            input_dir=None,
            output="artifacts/review_x/",
        )
        extra = build_cli_run_config_extra(args, source=CountSource(3))
        self.assertEqual(extra["source_type"], "count")
        self.assertEqual(extra["commits_count"], 3)
        self.assertFalse(extra["collect_context"])
        self.assertEqual(extra["exclude"], ["*.lock"])

    def test_hashes_source(self):
        args = argparse.Namespace(
            commits=None,
            commit_hashes=["abc1234", "def5678"],
            base=None,
            fork_point=None,
            exclude=None,
            max_lines=500,
            max_files=200,
            collect_context=True,
            max_context_files=10,
            max_context_lines=300,
            mode="multi",
            step=None,
            preset="extreme",
            diff_format="json",
            run_dir=None,
            input_dir=None,
            output="artifacts/review_x/",
        )
        extra = build_cli_run_config_extra(args, source=HashesSource(["abc1234", "def5678"]))
        self.assertEqual(extra["source_type"], "hashes")
        self.assertEqual(extra["commit_hashes"], ["abc1234", "def5678"])
        self.assertTrue(extra["collect_context"])


class TestWriteGitRunConfig(unittest.TestCase):
    def test_writes_without_base_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            args = argparse.Namespace(
                commits=2,
                commit_hashes=None,
                base=None,
                fork_point=None,
                exclude=None,
                max_lines=500,
                max_files=200,
                collect_context=True,
                max_context_files=10,
                max_context_lines=300,
                mode="multi",
                step=None,
                preset=None,
                diff_format="json",
                run_dir=None,
                input_dir=None,
                output="out/",
            )
            _write_git_run_config(run_dir, args, None, source=CountSource(2))
            data = json.loads((run_dir / "meta" / "run_config.json").read_text(encoding="utf-8"))
            self.assertEqual(data["source_type"], "count")
            self.assertEqual(data["commits_count"], 2)


class TestMultiModeIntegration(unittest.TestCase):
    @patch("git_review_prompt._write_rendered_agent_prompts")
    @patch("git_review_prompt._collect_git_review_data")
    @patch("git_review_prompt._resolve_pipeline_run_dir")
    @patch("git_review_prompt.set_step_status")
    @patch("git_review_prompt.print_step")
    def test_multi_n3_passes_through_collect(
        self,
        _print_step,
        _set_status,
        mock_resolve_run,
        mock_collect,
        _mock_prompts,
    ):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run_test"
            run_dir.mkdir()
            mock_resolve_run.return_value = run_dir
            source = CountSource(3)
            mock_collect.return_value = (
                source,
                [CommitInfo("a" * 40, "abc1234", "A", "m", "2025-01-01")],
                [FileChange(path="f.kt", status="MODIFIED", lines_added=1, lines_removed=0)],
                None,
                None,
            )
            parser = build_parser()
            args = parser.parse_args(["--mode", "multi", "-n", "3", "--run-dir", str(run_dir)])
            _run_pipeline_mode(args, "multi")
            mock_collect.assert_called_once()
            call_args = mock_collect.call_args[0][0]
            self.assertEqual(call_args.commits, 3)

            config = json.loads((run_dir / "meta" / "run_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["source_type"], "count")
            self.assertEqual(config["commits_count"], 3)

    @patch("git_review_prompt._run_pipeline_mode")
    def test_main_multi_delegates(self, mock_pipeline):
        with patch("sys.argv", ["prog", "--mode", "multi", "-n", "2"]):
            main()
        mock_pipeline.assert_called_once()
        args, mode = mock_pipeline.call_args[0]
        self.assertEqual(args.commits, 2)
        self.assertEqual(args.mode, "multi")
        self.assertEqual(mode, "multi")

    @patch("git_review_prompt._run_pipeline_mode")
    def test_main_light_delegates(self, mock_pipeline):
        with patch("sys.argv", ["prog", "--mode", "light", "-n", "1"]):
            main()
        mock_pipeline.assert_called_once()
        self.assertEqual(mock_pipeline.call_args[0][1], "light")


if __name__ == "__main__":
    unittest.main()
