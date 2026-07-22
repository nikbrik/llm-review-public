"""Runtime-only layout checks for the prod `llm_auto_review/` bundle."""

from __future__ import annotations

import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"


def _bundle_files() -> set[str]:
    return {
        path.relative_to(_WORKSPACE_ROOT).as_posix()
        for path in _BUNDLE_ROOT.rglob("*")
        if path.is_file()
    }


class TestRuntimeBundleLayout(unittest.TestCase):
    def test_bundle_excludes_meta_docs_and_packaging(self):
        files = _bundle_files()

        forbidden = {
            "llm_auto_review/pyproject.toml",
            "llm_auto_review/schemas/cases.schema.json",
            "llm_auto_review/schemas/crosslinks.schema.json",
            "llm_auto_review/schemas/feedback.schema.json",
            "llm_auto_review/schemas/findings.schema.json",
            "llm_auto_review/schemas/structured_diff.schema.json",
            "llm_auto_review/schemas/units_detailed.schema.json",
            "llm_auto_review/llm_git_utils/context/deps.py",
            "llm_auto_review/llm_git_utils/config/feedback.py",
            "llm_auto_review/llm_git_utils/run/cases_normalize.py",
            "llm_auto_review/llm_git_utils/run/findings_normalize.py",
            "llm_auto_review/llm_git_utils/run/input.py",
            "llm_auto_review/llm_git_utils/run/selective_adversarial.py",
            "llm_auto_review/llm_git_utils/run/semantic_gate.py",
            "llm_auto_review/llm_git_utils/run/units_normalize.py",
        }
        self.assertTrue(forbidden.isdisjoint(files))
        self.assertFalse(
            any(path.startswith("llm_auto_review/docs/") for path in files),
            "prod bundle must not contain docs/",
        )
        self.assertFalse(
            any(path.startswith("llm_auto_review/prompt_templates/agents/") for path in files),
            "prod bundle must not contain agent prompts",
        )
        self.assertFalse(
            any(path.startswith("llm_auto_review/schemas/") for path in files),
            "prod bundle must not contain multi/light schemas",
        )

    def test_bundle_keeps_runtime_entrypoints(self):
        expected = {
            "llm_auto_review/git_review_prompt.py",
            "llm_auto_review/__version__.py",
            "llm_auto_review/llm_git_utils/run/state.py",
            "llm_auto_review/prompt_templates/.default_preset",
            "llm_auto_review/prompt_templates/debate.md",
            "llm_auto_review/prompt_templates/expect.md",
            "llm_auto_review/prompt_templates/fragments/review_trust_boundary.md",
        }
        self.assertTrue(expected <= _bundle_files())

    def test_experimental_multi_light_copy_exists(self):
        expected = {
            "experiments/multi_light/README.md",
            "experiments/multi_light/llm_auto_review_multi/git_review_pipeline.py",
            "experiments/multi_light/llm_auto_review_multi/prompt_templates/agents/mapper.md",
            "experiments/multi_light/llm_auto_review_multi/schemas/findings.schema.json",
            "experiments/multi_light/.opencode/skills/review-flow/SKILL.md",
        }
        for rel in expected:
            self.assertTrue((_WORKSPACE_ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
