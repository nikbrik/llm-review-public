"""Adversarial verdict calibration in defender/judge prompts."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
_FRAGMENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "fragments"

if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import PromptRegistry, expand_fragments


class TestAdversarialCalibrationFragment(unittest.TestCase):
    def test_fragment_exists_and_covers_roles(self):
        path = _FRAGMENTS_DIR / "adversarial_verdict_calibration.md"
        text = path.read_text(encoding="utf-8")
        self.assertIn("defender", text.lower())
        self.assertIn("judge", text.lower())
        self.assertIn("case:", text)
        self.assertIn("dismissed", text.lower())

    def test_fragment_expands_in_judge_and_defender(self):
        registry = PromptRegistry()
        for key in ("judge", "defender"):
            raw = registry.load(key)
            self.assertIn("adversarial_verdict_calibration", raw)
            expanded = expand_fragments(raw, registry)
            self.assertIn("Уровни доказательства prosecution", expanded)
            self.assertNotIn("{{FRAGMENT:adversarial_verdict_calibration", expanded)


class TestJudgeCalibrationRules(unittest.TestCase):
    def test_judge_forbids_dispute_equals_reject(self):
        text = (_AGENTS_DIR / "judge.md").read_text(encoding="utf-8")
        self.assertIn("не автопилот", text.lower())
        self.assertIn("был спор", text.lower())

    def test_judge_prosecution_s_not_auto_reject(self):
        text = (_AGENTS_DIR / "judge.md").read_text(encoding="utf-8")
        self.assertIn("prosecution S", text)


class TestMapperLogicHandoff(unittest.TestCase):
    def test_handoff_in_mapper_and_logic(self):
        for name in ("mapper", "logic_reviewer"):
            raw = (_AGENTS_DIR / f"{name}.md").read_text(encoding="utf-8")
            self.assertIn("mapper_logic_handoff", raw)
        registry = PromptRegistry()
        for key in ("mapper", "logic_reviewer"):
            expanded = expand_fragments(registry.load(key), registry)
            self.assertIn("Mapper ↔ Logic handoff", expanded)

    def test_consolidated_includes_handoff(self):
        raw = (_AGENTS_DIR / "consolidated_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("mapper_logic_handoff", raw)


class TestMultiPromptStrengthening(unittest.TestCase):
    def test_mapper_review_scope_template(self):
        text = (_AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("## Intellect checklist", text)
        self.assertIn("## Ограничения для downstream", text)

    def test_logic_intellect_queue(self):
        text = (_AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("Intellect checklist", text)
        self.assertIn("intent_gap", text)

    def test_prosecutor_mandatory_high_case(self):
        text = (_AGENTS_DIR / "prosecutor.md").read_text(encoding="utf-8")
        self.assertIn("Обязательное обвинение", text)

    def test_judge_units_cross_check(self):
        text = (_AGENTS_DIR / "judge.md").read_text(encoding="utf-8")
        self.assertIn("Сверка с mapper", text)

    def test_defender_loads_unit(self):
        text = (_AGENTS_DIR / "defender.md").read_text(encoding="utf-8")
        self.assertIn("загрузи **unit**", text.lower())


class TestDefenderCalibrationRules(unittest.TestCase):
    def test_defender_confirmed_example_for_strong_prosecution(self):
        text = (_AGENTS_DIR / "defender.md").read_text(encoding="utf-8")
        self.assertIn('"recommended_verdict":"confirmed"', text)

    def test_defender_dismissed_requires_snippet(self):
        text = (_AGENTS_DIR / "defender.md").read_text(encoding="utf-8")
        self.assertIn("snippet", text.lower())
        self.assertIn("prosecution S", text)


if __name__ == "__main__":
    unittest.main()
