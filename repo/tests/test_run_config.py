"""Тесты записи meta/run_config.json."""

import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from llm_git_utils.run.state import build_cli_run_config_extra, write_run_config
from llm_git_utils.git.sources import BaseBranchResolution
from llm_git_utils.config.platform_rules import PlatformResolution


class TestRunConfig(unittest.TestCase):
    def test_write_run_config_creates_meta_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            path = write_run_config(
                run_dir,
                extra={"git_base": "origin/main", "git_fork_point": "abc123"},
            )
            self.assertTrue(path.exists())
            self.assertEqual(path.parent.name, "meta")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["git_base"], "origin/main")
            self.assertEqual(data["git_fork_point"], "abc123")
            self.assertIn("timestamp", data)

    def test_write_run_config_merges_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            write_run_config(run_dir, extra={"preset": "extreme"})
            write_run_config(run_dir, extra={"git_base": "main"})
            data = json.loads((run_dir / "meta" / "run_config.json").read_text(encoding="utf-8"))
            self.assertEqual(data["preset"], "extreme")
            self.assertEqual(data["git_base"], "main")

    def test_build_cli_extra_includes_hierarchy_diagnostics(self):
        resolution = BaseBranchResolution(
            base_branch="develop",
            fork_point="abc123",
            confidence="medium",
            method="branch_hierarchy",
            hierarchy_policy=".llm-review/branch_hierarchy.json",
            hierarchy_matched_pattern="feature/*",
            hierarchy_candidates=("develop",),
        )
        extra = build_cli_run_config_extra(Namespace(), resolution=resolution)
        self.assertEqual(extra["git_base"], "develop")
        self.assertEqual(extra["git_base_method"], "branch_hierarchy")
        self.assertEqual(extra["git_base_hierarchy_policy"], ".llm-review/branch_hierarchy.json")
        self.assertEqual(extra["git_base_hierarchy_matched_pattern"], "feature/*")
        self.assertEqual(extra["git_base_hierarchy_candidates"], ["develop"])

    def test_build_cli_extra_includes_platform_resolution(self):
        args = Namespace(
            _platform_resolution=PlatformResolution(
                platform_id="ios",
                source="auto_diff",
                reason="Swift diff paths dominate: Sources/App/View.swift",
            )
        )
        extra = build_cli_run_config_extra(args)
        self.assertEqual(extra["platform_id"], "ios")
        self.assertEqual(extra["platform_source"], "auto_diff")
        self.assertIn("Swift diff paths", extra["platform_reason"])


if __name__ == "__main__":
    unittest.main()
