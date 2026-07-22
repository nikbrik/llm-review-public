"""Smoke-check review commands against the production single-only CLI."""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
_TARGET_DOCS_ROOT = _REPO_ROOT / "target_docs" / "docs"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from git_review_prompt import build_parser


class TestReviewCommandMarkdown(unittest.TestCase):
    def test_opencode_default_is_single_mode_not_review_flow_agent(self):
        text = (_WORKSPACE_ROOT / ".opencode" / "commands" / "review.md").read_text(encoding="utf-8")
        self.assertNotIn("agent: review-flow", text)
        self.assertIn("-p ", text)
        self.assertIn("git_review_prompt.py", text)
        self.assertIn("single", text.lower())
        self.assertIn("experiments/multi_light", text)
        self.assertNotIn("--step mapper", text)
        self.assertNotIn("--mode multi", text)

    def test_opencode_uses_official_argument_placeholders(self):
        text = (_WORKSPACE_ROOT / ".opencode" / "commands" / "review.md").read_text(encoding="utf-8")
        self.assertIn("$ARGUMENTS = $ARGUMENTS", text)
        self.assertIn("$1 = $1", text)
        self.assertIn("Разрешение пресета", text)
        self.assertNotIn("name: MODE", text)

    def test_review_commands_ask_for_preset_with_question(self):
        for rel in (
            ".opencode/commands/review.md",
            ".clinerules/workflows/review.md",
            ".cursor/commands/review.md",
            ".roo/commands/review.md",
            ".kilocode/commands/review-custom.md",
            ".kilo/command/review-custom.md",
        ):
            text = (_WORKSPACE_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("с помощью инструмента `question`", text, rel)
            self.assertIn("Какой preset использовать?", text, rel)
            self.assertIn("сейчас `deep`", text, rel)

    def test_removed_opencode_review_flow_assets_are_experimental(self):
        self.assertFalse((_WORKSPACE_ROOT / ".opencode" / "agents").exists())
        self.assertFalse((_WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow").exists())
        self.assertTrue((_WORKSPACE_ROOT / ".opencode" / "skills" / "deep-thinking" / "SKILL.md").is_file())
        self.assertTrue((_WORKSPACE_ROOT / "experiments" / "multi_light" / ".opencode" / "agents").exists())
        self.assertTrue(
            (_WORKSPACE_ROOT / "experiments" / "multi_light" / ".opencode" / "skills" / "review-flow" / "SKILL.md").is_file()
        )

    def test_opencode_cline_copy_set_keeps_dev_helpers(self):
        result = subprocess.run(
            ["git", "ls-files", ".opencode", ".clinerules"],
            cwd=_WORKSPACE_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        actual = set(result.stdout.splitlines())
        self.assertEqual(
            {
                ".opencode/commands/review.md",
                ".opencode/commands/task.md",
                ".opencode/skills/deep-thinking/SKILL.md",
                ".clinerules/00-llm-auto-review.md",
                ".clinerules/01-review-trust-boundary.md",
                ".clinerules/workflows/review.md",
                ".clinerules/workflows/task.md",
            },
            actual,
        )

    def test_roo_kilo_cursor_commands_are_single_only(self):
        for rel in (
            ".roo/commands/review.md",
            ".kilocode/commands/review-custom.md",
            ".kilo/command/review-custom.md",
            ".cursor/commands/review.md",
        ):
            text = (_WORKSPACE_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("git_review_prompt.py", text, rel)
            self.assertIn("-p ", text, rel)
            self.assertIn("single", text.lower(), rel)
            self.assertNotIn("--step mapper", text, rel)
            self.assertNotIn("--mode multi", text, rel)

    def test_cline_workflows_exist(self):
        workflows = _WORKSPACE_ROOT / ".clinerules" / "workflows"
        for name in ("review.md", "task.md"):
            path = workflows / name
            self.assertTrue(path.exists(), name)
            text = path.read_text(encoding="utf-8")
            self.assertIn("<task_objective>", text)
            self.assertIn("<detailed_sequence_of_steps>", text)
        self.assertIn("git_review_prompt.py", (workflows / "review.md").read_text(encoding="utf-8"))
        self.assertIn("repo/TASKS", (workflows / "task.md").read_text(encoding="utf-8"))

    def test_trust_boundary_rules_are_single_only(self):
        paths = [
            _WORKSPACE_ROOT / ".clinerules" / "01-review-trust-boundary.md",
            _WORKSPACE_ROOT / ".kilocode" / "rules" / "01-review-trust-boundary.md",
            _WORKSPACE_ROOT / ".cursor" / "rules" / "llm-auto-review.mdc",
        ]
        for path in paths:
            text = path.read_text(encoding="utf-8")
            self.assertIn("git_review_prompt.py", text)
            self.assertIn("не", text.lower())
            self.assertNotIn("input/raw_diff.json", text)

    def test_deep_thinking_entry_points_exist(self):
        for rel in (
            ".opencode/skills/deep-thinking/SKILL.md",
            ".kilocode/commands/deep-thinking.md",
            ".kilo/skill/deep-thinking/SKILL.md",
            ".cursor/commands/deep-thinking.md",
            ".cursor/rules/deep-thinking.mdc",
        ):
            path = _WORKSPACE_ROOT / rel
            self.assertTrue(path.exists(), rel)
            self.assertIn(".agents/skills/deep-thinking/SKILL.md", path.read_text(encoding="utf-8"))

    def test_parser_exposes_only_single_cli_surface(self):
        parser = build_parser()
        flags = {a.dest for a in parser._actions}  # noqa: SLF001
        for flag in (
            "preset",
            "commits",
            "commit_hashes",
            "base",
            "fork_point",
            "mode",
            "split_phases",
            "diff_format",
        ):
            self.assertIn(flag, flags, f"parser missing --{flag}")
        for removed in (
            "step",
            "run_dir",
            "input_dir",
            "finalize_step",
            "adversarial",
            "build_adversarial_scope",
            "no_inject_feedback",
        ):
            self.assertNotIn(removed, flags, f"parser still exposes {removed}")


class TestUserGuideReferences(unittest.TestCase):
    def test_user_guide_linked_paths_exist(self):
        guide = (_TARGET_DOCS_ROOT / "user_guide.md").read_text(encoding="utf-8")
        self.assertNotIn("legacy", guide.lower())
        self.assertIn("/review", guide)
        self.assertIn("experiments/multi_light", guide)
        paths = re.findall(r"`([^`]+\.(?:py|md))`", guide)
        required = {
            "llm_auto_review/git_review_prompt.py",
            "platform_rules.md",
        }
        for req in required:
            self.assertTrue(req in paths or req in guide, f"user_guide should mention {req}")


if __name__ == "__main__":
    unittest.main()
