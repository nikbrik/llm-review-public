"""Judge input parity и структура review_result.md (PRIORITY_C_JUDGE_INPUT_PARITY_07)."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import PromptRegistry
from prompt_templates.validators import (
    CANONICAL_REVIEW_RESULT_HEADINGS,
    JUDGE_CANONICAL_INPUT_PATHS,
    validate_review_result_markdown,
)

_JUDGE_TEMPLATE = _BUNDLE_ROOT / "prompt_templates" / "agents" / "judge.md"
_JUDGE_WRAPPER = _WORKSPACE_ROOT / ".opencode" / "agents" / "judge.md"


def _valid_review_result() -> str:
    return "\n".join(
        [
            "## Обзор изменений",
            "- PR overview.",
            "",
            "## Ожидания после изменений",
            "- Expectations listed.",
            "",
            "## Внутренний спор по кандидатам",
            "- F-L001: prosecutor vs defender → [ОТВЕРГНУТО]",
            "",
            "## Найденные баги и проблемы",
            "1. F-L002 [ПОДТВЕРЖДЕНО] critical issue.",
            "",
            "## Резюме",
            "- 1 confirmed bug.",
            "",
            "## ПОДОЗРЕНИЯ",
            "- F-L003 [НУЖНА РУЧНАЯ ПРОВЕРКА]: check flag semantics.",
        ]
    )


class TestJudgeCanonicalInputs(unittest.TestCase):
    """Wrapper, template и docs описывают один input set."""

    def test_template_lists_all_canonical_paths(self):
        text = _JUDGE_TEMPLATE.read_text(encoding="utf-8")
        for path in JUDGE_CANONICAL_INPUT_PATHS:
            self.assertIn(path, text, f"judge.md must reference {path}")

    def test_wrapper_lists_all_canonical_paths(self):
        text = _JUDGE_WRAPPER.read_text(encoding="utf-8")
        for path in JUDGE_CANONICAL_INPUT_PATHS:
            self.assertIn(path, text, f"judge wrapper must reference {path}")

    def test_judge_forbids_raw_diff(self):
        for path in (_JUDGE_TEMPLATE, _JUDGE_WRAPPER):
            content = path.read_text(encoding="utf-8").lower()
            self.assertNotIn("raw_diff", content)
            self.assertNotIn("raw_diff_path", content)

    def test_judge_template_empty_input_guidance(self):
        text = _JUDGE_TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("пуст", text.lower())
        self.assertIn("prosecution", text.lower())


class TestReviewResultMarkdownValidator(unittest.TestCase):
    """Структурная проверка review_result.md."""

    def test_valid_sample_passes(self):
        self.assertEqual(validate_review_result_markdown(_valid_review_result()), [])

    def test_missing_heading_fails(self):
        text = _valid_review_result().replace("## ПОДОЗРЕНИЯ", "")
        errors = validate_review_result_markdown(text)
        self.assertTrue(any("ПОДОЗРЕНИЯ" in e for e in errors))

    def test_wrong_heading_order_fails(self):
        parts = _valid_review_result().split("\n\n")
        swapped = "\n\n".join([parts[3], parts[2], parts[0], parts[1], parts[4], parts[5]])
        errors = validate_review_result_markdown(swapped)
        self.assertTrue(any("order" in e for e in errors))

    def test_dismissed_in_bugs_section_fails(self):
        text = _valid_review_result().replace(
            "1. F-L002 [ПОДТВЕРЖДЕНО] critical issue.",
            "1. F-L001 [ОТВЕРГНУТО] should not be here.",
        )
        errors = validate_review_result_markdown(text)
        self.assertTrue(any("ОТВЕРГНУТО" in e for e in errors))

    def test_confirmed_in_dispute_section_fails(self):
        text = _valid_review_result().replace(
            "- F-L001: prosecutor vs defender → [ОТВЕРГНУТО]",
            "- F-L001 [ПОДТВЕРЖДЕНО] misplaced",
        )
        errors = validate_review_result_markdown(text)
        self.assertTrue(any("dispute" in e for e in errors))


class TestJudgeTemplateMarkdownExample(unittest.TestCase):
    def test_rendered_example_matches_canonical_headings(self):
        text = PromptRegistry().load("judge")
        blocks = re.findall(r"```markdown\s*\n(.*?)\n```", text, re.DOTALL)
        self.assertGreaterEqual(len(blocks), 1)
        example = blocks[0]
        for heading in CANONICAL_REVIEW_RESULT_HEADINGS:
            self.assertIn(heading, example)
        positions = [example.find(h) for h in CANONICAL_REVIEW_RESULT_HEADINGS]
        self.assertEqual(positions, sorted(positions))

    def test_judge_documents_logic_chain(self):
        text = _JUDGE_TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("expectation → finding → verdict", text.lower())
        self.assertIn("**Expectation:**", text)
        self.assertIn("case:", text)


def _valid_logic_review_result() -> str:
    return "\n".join(
        [
            "## Обзор изменений",
            "- PR overview.",
            "",
            "## Ожидания после изменений",
            "- Premium access expectations.",
            "",
            "## Внутренний спор по кандидатам",
            "- F-L001: expectation → case: isPremium=true -> expected premium, actual paywall → подтверждено",
            "",
            "## Найденные баги и проблемы",
            "1. **F-L001** [ПОДТВЕРЖДЕНО] Premium branch opens paywall",
            "   - **Expectation:** premium users keep access",
            "   - **Finding:** case: isPremium=true, newFeatureEnabled=false -> expected premium, actual paywall",
            "   - **Verdict:** [ПОДТВЕРЖДЕНО] — prosecutor proved scenario",
            "",
            "## Резюме",
            "- 1 confirmed logic bug.",
            "",
            "## ПОДОЗРЕНИЯ",
            "- None.",
        ]
    )


class TestJudgeLogicBlockValidator(unittest.TestCase):
    """Пример review_result с logic-цепочкой проходит validate_review_result_markdown (E2)."""

    def test_logic_chain_sample_passes_validator(self):
        self.assertEqual(validate_review_result_markdown(_valid_logic_review_result()), [])


if __name__ == "__main__":
    unittest.main()
