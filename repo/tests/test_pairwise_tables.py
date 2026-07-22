"""Regression tests for pairwise flag combos (PRIORITY_P5)."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
FRAGMENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "fragments"

_PAIRWISE_MARKERS = (
    "pairwise_table",
    "Pairwise mode",
    "pairwise",
    "(pairwise)",
    "4+",
    "2–3",
)


class TestMapperPairwiseTable(unittest.TestCase):
    def test_mapper_documents_pairwise_table_tag(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("pairwise_table", content)
        self.assertIn("truth_table_required", content)
        self.assertIn("4+", content)
        self.assertIn("2–3", content)

    def test_mapper_four_flag_example_includes_pairwise_table(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        matches = re.findall(r"```json\s*\n(\{.*?\})\n```", content, re.DOTALL)
        four_flag = None
        for block in matches:
            obj = json.loads(block)
            tags = obj.get("risk_tags", [])
            if "pairwise_table" in tags:
                four_flag = obj
                break
        self.assertIsNotNone(four_flag, "expected JSON example with pairwise_table")
        self.assertIn("truth_table_required", four_flag["risk_tags"])
        snippet = four_flag["snippet"].lower()
        self.assertIn("ispremium", snippet)
        self.assertIn("trialenabled", snippet.replace("_", ""))
        self.assertIn("experiment", snippet)
        self.assertIn("region", snippet)

    def test_mapper_quality_gate_pairwise_threshold(self):
        content = (AGENTS_DIR / "mapper.md").read_text(encoding="utf-8")
        self.assertIn("4+ переменными таблицы", content)
        self.assertIn("2–3 переменные", content)


class TestLogicReviewerPairwiseMode(unittest.TestCase):
    def test_mandatory_pairwise_section(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("### Pairwise mode", content)
        lowered = content.lower()
        for marker in _PAIRWISE_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_pairwise_case_evidence_and_mechanism(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(content, r"case:\s*\(pairwise\)")
        self.assertIn("flag-off", content.lower())
        self.assertIn("flag-on", content.lower())

    def test_threshold_documented_in_logic_reviewer(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("2–3", content)
        self.assertIn("4+", content)


class TestOutputContractsPairwise(unittest.TestCase):
    def test_risk_tags_document_pairwise_table(self):
        content = (FRAGMENTS_DIR / "output_contracts.md").read_text(encoding="utf-8")
        self.assertIn("pairwise_table", content)
        self.assertIn("4+ vars", content)


if __name__ == "__main__":
    unittest.main()
