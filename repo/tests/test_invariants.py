"""Regression tests for mapper invariants + logic invariant check (PRIORITY_P2)."""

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

from prompt_templates.validators import HAS_JSONSCHEMA, validate_json_object, validate_jsonl

AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "invariants"
SCHEMAS_DIR = _BUNDLE_ROOT / "schemas"

_INVARIANT_MARKERS = (
    "invariants",
    "Invariant check",
    "invariant:",
    "любом",
    "достижимом пути",
)


def _read_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestLogicReviewerInvariants(unittest.TestCase):
    def test_mandatory_invariant_section(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("## Invariant check", content)
        lowered = content.lower()
        for marker in _INVARIANT_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_invariant_evidence_convention_documented(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(content, r"invariant:\s*\w")

    def test_process_includes_invariant_step_after_trace(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        trace_pos = content.find("## Execution trace")
        invariant_pos = content.find("## Invariant check")
        process_pos = content.find("## Process")
        self.assertLess(trace_pos, invariant_pos)
        self.assertLess(invariant_pos, process_pos)
        process_block = content[process_pos:]
        trace_step = process_block.find("Execution trace")
        invariant_step = process_block.find("Invariant check")
        self.assertLess(trace_step, invariant_step)


class TestMapperInvariants(unittest.TestCase):
    def test_mapper_documents_invariants_field(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("invariants", content)
        self.assertIn("access", content)
        self.assertIn("feature_flag", content)
        self.assertIn("data_contract", content)

    def test_mapper_example_includes_invariants(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        matches = re.findall(r"```json\s*\n(\{.*?\})\n```", content, re.DOTALL)
        has_invariants = False
        for block in matches:
            obj = json.loads(block)
            if obj.get("invariants"):
                has_invariants = True
        self.assertTrue(has_invariants, "mapper example must include invariants array")


class TestPremiumInvariantFixture(unittest.TestCase):
    def test_units_fixture_has_invariants_and_validates(self):
        path = FIXTURES_DIR / "units_premium_invariant.jsonl"
        errors = validate_jsonl(path, SCHEMAS_DIR / "units_detailed.schema.json")
        self.assertEqual(errors, [], f"fixture unit invalid: {errors}")

        units = _read_jsonl(path)
        self.assertEqual(len(units), 1)
        inv = units[0]["invariants"]
        self.assertGreaterEqual(len(inv), 1)
        self.assertLessEqual(len(inv), 5)
        self.assertIn("access", units[0]["risk_tags"])

    def test_findings_fixture_valid_and_cites_invariant(self):
        findings_path = FIXTURES_DIR / "findings_invariant_violation.jsonl"
        errors = validate_jsonl(findings_path, SCHEMAS_DIR / "findings.schema.json")
        self.assertEqual(errors, [], f"fixture finding invalid: {errors}")

        findings = _read_jsonl(findings_path)
        self.assertEqual(len(findings), 1)
        evidence = findings[0]["evidence"]
        self.assertTrue(
            evidence.startswith("invariant:"),
            f"evidence must start with invariant:, got: {evidence!r}",
        )
        self.assertIn("expected", evidence)
        self.assertIn("actual", evidence)


class TestSchemaInvariantsOptional(unittest.TestCase):
    def test_units_without_invariants_still_valid(self):
        repair_valid = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "repair"
            / "mapper_units_valid.jsonl"
        )
        errors = validate_jsonl(
            repair_valid, SCHEMAS_DIR / "units_detailed.schema.json"
        )
        self.assertEqual(errors, [])

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema required for minItems/maxItems")
    def test_rejects_empty_invariants_array(self):
        schema_path = SCHEMAS_DIR / "units_detailed.schema.json"
        bad = {
            "unit_id": "U-099",
            "file": "X.kt",
            "kind": "logic",
            "intent": "x",
            "old_behavior": "a",
            "new_behavior": "b",
            "expectations": ["e1"],
            "invariants": [],
        }
        errors = validate_json_object(bad, schema_path)
        self.assertTrue(errors, "empty invariants array must fail validation")

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema required for minItems/maxItems")
    def test_rejects_more_than_five_invariants(self):
        schema_path = SCHEMAS_DIR / "units_detailed.schema.json"
        bad = {
            "unit_id": "U-099",
            "file": "X.kt",
            "kind": "logic",
            "intent": "x",
            "old_behavior": "a",
            "new_behavior": "b",
            "expectations": ["e1"],
            "invariants": [f"rule {i}" for i in range(6)],
        }
        errors = validate_json_object(bad, schema_path)
        self.assertTrue(errors, "more than 5 invariants must fail validation")


class TestProsecutorInvariants(unittest.TestCase):
    def test_prosecutor_documents_invariant_for_units_with_invariants(self):
        content = (AGENTS_DIR / "prosecutor.md").read_text(encoding="utf-8")
        self.assertIn("invariants", content)
        self.assertIn("invariant:", content)


class TestJudgeInvariants(unittest.TestCase):
    def test_judge_documents_invariant_chain(self):
        content = (AGENTS_DIR / "judge.md").read_text(encoding="utf-8")
        self.assertIn("invariant:", content)
        self.assertIn("invariants", content)


class TestConsolidatedInvariants(unittest.TestCase):
    def test_consolidated_reviewer_mentions_invariant(self):
        content = (AGENTS_DIR / "consolidated_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("invariants", content)
        self.assertIn("invariant:", content)


class TestOutputContractsInvariants(unittest.TestCase):
    def test_output_contracts_documents_invariants_field(self):
        fragment = (
            _BUNDLE_ROOT / "prompt_templates" / "fragments" / "output_contracts.md"
        ).read_text(encoding="utf-8")
        self.assertIn("invariants", fragment)
        self.assertIn("invariant:", fragment)


if __name__ == "__main__":
    unittest.main()
