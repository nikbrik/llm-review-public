"""Regression tests for state transition tables (PRIORITY_P3)."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates.validators import validate_jsonl

AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "state_transitions"
SCHEMAS_DIR = _BUNDLE_ROOT / "schemas"

_TRANSITION_MARKERS = (
    "state_transition_required",
    "State transitions",
    "transition:",
    "state×event",
)


def _read_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestLogicReviewerStateTransitions(unittest.TestCase):
    def test_mandatory_state_transitions_section(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("## State transitions", content)
        lowered = content.lower()
        for marker in _TRANSITION_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_transition_evidence_convention_documented(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(content, r"transition:\s*from=")

    def test_truth_table_vs_state_transition_documented(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("truth table", content.lower())
        self.assertIn("оба", content.lower())
        self.assertIn("state_transition_required", content)
        self.assertIn("truth_table_required", content)


class TestMapperStateTransitionRequired(unittest.TestCase):
    def test_mapper_documents_state_transition_required_tag(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("state_transition_required", content)
        self.assertIn("navigation", content.lower())

    def test_mapper_example_includes_state_transition_required(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        matches = re.findall(r"```json\s*\n(\{.*?\})\n```", content, re.DOTALL)
        tags_found = []
        for block in matches:
            obj = json.loads(block)
            tags_found.extend(obj.get("risk_tags", []))
        self.assertIn("state_transition_required", tags_found)

    def test_can_coexist_with_truth_table_documented(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("state_transition_required", content)
        self.assertIn("truth_table_required", content)
        self.assertIn("можно", content.lower())


class TestNavigationTransitionFixture(unittest.TestCase):
    def test_units_fixture_marked_state_transition_required(self):
        units = _read_jsonl(FIXTURES_DIR / "units_navigation_back.jsonl")
        self.assertEqual(len(units), 1)
        tags = units[0]["risk_tags"]
        self.assertIn("state_transition_required", tags)
        self.assertIn("navigation", tags)

    def test_findings_fixture_valid_and_cites_transition(self):
        findings_path = FIXTURES_DIR / "findings_wrong_back_target.jsonl"
        errors = validate_jsonl(findings_path, SCHEMAS_DIR / "findings.schema.json")
        self.assertEqual(errors, [], f"fixture finding invalid: {errors}")

        findings = _read_jsonl(findings_path)
        self.assertEqual(len(findings), 1)
        evidence = findings[0]["evidence"]
        self.assertTrue(
            evidence.startswith("transition:"),
            f"evidence must start with transition:, got: {evidence!r}",
        )
        self.assertIn("from=", evidence)
        self.assertIn("event=", evidence)
        self.assertIn("expected", evidence)
        self.assertIn("actual", evidence)


class TestProsecutorStateTransitions(unittest.TestCase):
    def test_prosecutor_documents_transition_for_state_units(self):
        content = (AGENTS_DIR / "prosecutor.md").read_text(encoding="utf-8")
        self.assertIn("state_transition_required", content)
        self.assertIn("transition:", content)


class TestJudgeStateTransitions(unittest.TestCase):
    def test_judge_documents_transition_chain(self):
        content = (AGENTS_DIR / "judge.md").read_text(encoding="utf-8")
        self.assertIn("transition:", content)
        self.assertIn("state_transition_required", content)


class TestConsolidatedStateTransitions(unittest.TestCase):
    def test_consolidated_reviewer_mentions_transition(self):
        content = (AGENTS_DIR / "consolidated_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("state_transition_required", content)
        self.assertIn("transition:", content)


class TestOutputContractsStateTransitions(unittest.TestCase):
    def test_output_contracts_documents_transition_prefix(self):
        fragment = (
            _BUNDLE_ROOT / "prompt_templates" / "fragments" / "output_contracts.md"
        ).read_text(encoding="utf-8")
        self.assertIn("state_transition_required", fragment)
        self.assertIn("transition:", fragment)


if __name__ == "__main__":
    unittest.main()
