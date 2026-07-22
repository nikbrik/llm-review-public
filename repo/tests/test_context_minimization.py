"""Контракт минимизации контекста: только mapper читает raw diff."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import PromptRegistry, render_agent_prompt

_AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
_OPENCODE_AGENTS_DIR = _WORKSPACE_ROOT / ".opencode" / "agents"

_NON_MAPPER_TEMPLATES = [
    "logic_reviewer.md",
    "architecture_reviewer.md",
    "prosecutor.md",
    "defender.md",
    "judge.md",
]

_NON_MAPPER_OPENCODE = [
    "logic-reviewer.md",
    "architecture-reviewer.md",
    "prosecutor.md",
    "defender.md",
    "judge.md",
]


class TestContextMinimizationTemplates(unittest.TestCase):
    """RAW_DIFF_PATH и raw_diff — только у mapper."""

    def test_raw_diff_path_only_in_mapper_template(self):
        offenders: list[str] = []
        for path in sorted(_AGENTS_DIR.glob("*.md")):
            content = path.read_text(encoding="utf-8")
            if "RAW_DIFF_PATH" in content and path.name != "mapper.md":
                offenders.append(path.name)
        self.assertEqual(
            offenders,
            [],
            f"RAW_DIFF_PATH must be only in mapper.md, found in: {offenders}",
        )

    def test_mapper_template_has_raw_diff_path(self):
        content = (_AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("RAW_DIFF_PATH", content)

    def test_non_mapper_templates_forbid_raw_diff(self):
        for name in _NON_MAPPER_TEMPLATES:
            content = (_AGENTS_DIR / name).read_text(encoding="utf-8")
            self.assertNotIn(
                "RAW_DIFF_PATH",
                content,
                f"{name} must not reference RAW_DIFF_PATH",
            )
            self.assertNotIn(
                "raw_diff",
                content.lower(),
                f"{name} must not mention raw_diff",
            )

    def test_mapper_snippet_downstream_guidance(self):
        content = (_AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("snippet", content)
        self.assertIn("downstream", content.lower())


class TestContextMinimizationOpenCodeWrappers(unittest.TestCase):
    """OpenCode wrappers согласованы с prompt templates."""

    def test_only_mapper_opencode_mentions_raw_diff(self):
        for name in _NON_MAPPER_OPENCODE:
            content = (_OPENCODE_AGENTS_DIR / name).read_text(encoding="utf-8")
            self.assertNotIn(
                "raw_diff",
                content,
                f".opencode/agents/{name} must not mention raw_diff",
            )

    def test_mapper_opencode_reads_raw_diff(self):
        content = (_OPENCODE_AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("raw_diff", content)

    def test_mapper_only_reads_big_diff_in_wrappers(self):
        mapper = (_OPENCODE_AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("единственный", mapper.lower())


class TestContextMinimizationRenderedPrompts(unittest.TestCase):
    """Отрендеренные non-mapper prompts не содержат путь к raw_diff.md."""

    def test_rendered_non_mapper_prompts_exclude_raw_diff_path(self):
        registry = PromptRegistry()
        with tempfile.TemporaryDirectory() as tmpdir:
            run = Path(tmpdir)
            (run / "input").mkdir(parents=True)
            for key in registry.list_keys():
                if key == "mapper":
                    continue
                rendered = render_agent_prompt(key, run, registry=registry)
                self.assertNotIn(
                    "raw_diff.md",
                    rendered,
                    f"Rendered {key} must not expose raw_diff.md path",
                )
                self.assertNotIn(
                    "RAW_DIFF_PATH",
                    rendered,
                    f"Rendered {key} must not contain RAW_DIFF_PATH placeholder",
                )


if __name__ == "__main__":
    unittest.main()
