"""Regression tests for execution trace / Chain of Simulation (PRIORITY_P1)."""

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
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "execution_trace"
SCHEMAS_DIR = _BUNDLE_ROOT / "schemas"

_TRACE_MARKERS = (
    "execution_trace_required",
    "Execution trace",
    "Chain of Simulation",
    "trace:",
)


def _read_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestLogicReviewerExecutionTrace(unittest.TestCase):
    def test_mandatory_execution_trace_section(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("## Execution trace", content)
        lowered = content.lower()
        for marker in _TRACE_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_trace_evidence_convention_documented(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(content, r"trace:\s*input")

    def test_skips_trace_when_truth_table_required(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("Не выполняй execution trace", content)
        self.assertIn("truth_table_required", content)


class TestMapperExecutionTraceRequired(unittest.TestCase):
    def test_mapper_documents_execution_trace_required_tag(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("execution_trace_required", content)
        self.assertIn("цикл", content.lower())

    def test_mapper_example_includes_execution_trace_required(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        matches = re.findall(r"```json\s*\n(\{.*?\})\n```", content, re.DOTALL)
        tags_found = []
        for block in matches:
            obj = json.loads(block)
            tags_found.extend(obj.get("risk_tags", []))
        self.assertIn("execution_trace_required", tags_found)

    def test_mutually_exclusive_with_truth_table(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("не", content.lower())
        self.assertIn("truth_table_required", content)
        self.assertIn("execution_trace_required", content)


class TestLoopOffByOneFixture(unittest.TestCase):
    def test_units_fixture_marked_execution_trace_required(self):
        units = _read_jsonl(FIXTURES_DIR / "units_loop_off_by_one.jsonl")
        self.assertEqual(len(units), 1)
        tags = units[0]["risk_tags"]
        self.assertIn("execution_trace_required", tags)
        self.assertNotIn("truth_table_required", tags)

    def test_findings_fixture_valid_and_cites_trace(self):
        findings_path = FIXTURES_DIR / "findings_off_by_one.jsonl"
        errors = validate_jsonl(findings_path, SCHEMAS_DIR / "findings.schema.json")
        self.assertEqual(errors, [], f"fixture finding invalid: {errors}")

        findings = _read_jsonl(findings_path)
        self.assertEqual(len(findings), 1)
        evidence = findings[0]["evidence"]
        self.assertTrue(
            evidence.startswith("trace:"),
            f"evidence must start with trace:, got: {evidence!r}",
        )
        self.assertIn("input=", evidence)
        self.assertIn("expected", evidence)
        self.assertIn("actual", evidence)


class TestProsecutorExecutionTrace(unittest.TestCase):
    _TRACE_MARKERS = (
        "execution_trace_required",
        "trace:",
        "execution trace",
    )

    def test_prosecutor_documents_trace_for_execution_units(self):
        content = (AGENTS_DIR / "prosecutor.md").read_text(encoding="utf-8")
        self.assertIn("execution_trace_required", content)
        lowered = content.lower()
        for marker in self._TRACE_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")


class TestJudgeExecutionTrace(unittest.TestCase):
    def test_judge_documents_trace_chain(self):
        content = (AGENTS_DIR / "judge.md").read_text(encoding="utf-8")
        self.assertIn("trace:", content)
        self.assertIn("execution_trace_required", content)


class TestConsolidatedExecutionTrace(unittest.TestCase):
    def test_consolidated_reviewer_mentions_trace(self):
        content = (AGENTS_DIR / "consolidated_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("execution_trace_required", content)
        self.assertIn("trace:", content)


class TestOutputContractsExecutionTrace(unittest.TestCase):
    def test_output_contracts_documents_trace_prefix(self):
        fragment = (
            _BUNDLE_ROOT / "prompt_templates" / "fragments" / "output_contracts.md"
        ).read_text(encoding="utf-8")
        self.assertIn("execution_trace_required", fragment)
        self.assertIn("trace:", fragment)


if __name__ == "__main__":
    unittest.main()
