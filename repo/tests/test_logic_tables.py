"""Regression tests for truth/decision tables (PRIORITY_C_LOGIC_TABLES_10)."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates.validators import validate_jsonl

AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "logic_tables"
SCHEMAS_DIR = _BUNDLE_ROOT / "schemas"

_TRUTH_TABLE_MARKERS = (
    "truth_table_required",
    "Truth / decision tables",
    "decision table",
    "truth table",
)


def _read_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestLogicReviewerTemplate(unittest.TestCase):
    """logic_reviewer.md содержит обязательный блок про truth/decision tables."""

    def test_mandatory_truth_decision_table_section(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("## Truth / decision tables", content)
        lowered = content.lower()
        for marker in _TRUTH_TABLE_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_case_evidence_convention_documented(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(content, r"case:\s*\w")

    def test_single_condition_exempt_from_full_table(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("Не строй таблицу", content)
        self.assertIn("одним простым условием", content)


class TestMapperTruthTableRequired(unittest.TestCase):
    def test_mapper_documents_truth_table_required_tag(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("truth_table_required", content)
        self.assertIn("2+ независимых условий", content)

    def test_mapper_example_includes_truth_table_required(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        match = re.search(r"```json\s*\n(\{.*?\})\n```", content, re.DOTALL)
        self.assertIsNotNone(match)
        example = json.loads(match.group(1))
        self.assertIn("truth_table_required", example.get("risk_tags", []))


class TestInvertedFlagFixture(unittest.TestCase):
    """Двухфлаговый unit с инвертированной комбинацией → finding с case: в evidence."""

    def test_units_fixture_marked_truth_table_required(self):
        units = _read_jsonl(FIXTURES_DIR / "units_two_flags_inverted.jsonl")
        self.assertEqual(len(units), 1)
        self.assertIn("truth_table_required", units[0]["risk_tags"])
        snippet = units[0]["snippet"].lower()
        self.assertIn("ispremium", snippet)
        self.assertIn("newfeatureenabled", snippet.replace("_", ""))

    def test_findings_fixture_valid_and_cites_table_row(self):
        findings_path = FIXTURES_DIR / "findings_inverted_flag.jsonl"
        errors = validate_jsonl(findings_path, SCHEMAS_DIR / "findings.schema.json")
        self.assertEqual(errors, [], f"fixture finding invalid: {errors}")

        findings = _read_jsonl(findings_path)
        self.assertEqual(len(findings), 1)
        evidence = findings[0]["evidence"]
        self.assertTrue(
            evidence.startswith("case:"),
            f"evidence must start with case:, got: {evidence!r}",
        )
        self.assertIn("isPremium=true", evidence)
        self.assertIn("newFeatureEnabled=false", evidence)
        self.assertIn("expected", evidence)
        self.assertIn("actual", evidence)

    def test_mechanism_references_truth_table_row(self):
        findings = _read_jsonl(FIXTURES_DIR / "findings_inverted_flag.jsonl")
        mechanism = findings[0]["mechanism"].lower()
        self.assertIn("truth table", mechanism)


class TestProsecutorLogicTables(unittest.TestCase):
    """prosecutor.md требует case: для truth_table_required findings (PRIORITY_E1)."""

    _CASE_MARKERS = (
        "truth_table_required",
        "case:",
        "truth tables",
        "execution trace",
    )

    def test_prosecutor_mandatory_truth_table_section(self):
        content = (AGENTS_DIR / "prosecutor.md").read_text(encoding="utf-8")
        self.assertIn("## Logic findings", content)
        self.assertIn("truth tables", content.lower())
        lowered = content.lower()
        for marker in self._CASE_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_prosecutor_example_includes_case_prefix(self):
        content = (AGENTS_DIR / "prosecutor.md").read_text(encoding="utf-8")
        match = re.search(r"```json\s*\n(\{.*?\})\n```", content, re.DOTALL)
        self.assertIsNotNone(match)
        example = json.loads(match.group(1))
        self.assertTrue(
            example.get("argument", "").startswith("case:"),
            "prosecutor example argument must start with case:",
        )

    def test_output_contracts_prosecution_example_has_case(self):
        fragment = (
            _BUNDLE_ROOT / "prompt_templates" / "fragments" / "output_contracts.md"
        ).read_text(encoding="utf-8")
        section = fragment.split("## 3. `prosecutor/prosecution_cases.jsonl`", 1)[-1]
        match = re.search(r"```json\s*\n(\{.*?\})\n```", section, re.DOTALL)
        self.assertIsNotNone(match)
        example = json.loads(match.group(1))
        self.assertIn("case:", example.get("argument", ""))


class TestSimpleConditionNegative(unittest.TestCase):
    """Одно условие без truth_table_required — таблица не обязательна."""

    def test_single_condition_unit_without_truth_table_required(self):
        units = _read_jsonl(FIXTURES_DIR / "units_single_condition.jsonl")
        self.assertNotIn("truth_table_required", units[0].get("risk_tags", []))

    def test_mapper_quality_gate_excludes_simple_units_from_tag(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("Простые одноветочные", content)
        self.assertIn("без `truth_table_required`", content)


if __name__ == "__main__":
    unittest.main()
