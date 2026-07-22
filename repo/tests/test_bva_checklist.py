"""Regression tests for BVA / default-path checklist (PRIORITY_P4)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"

_BVA_MARKERS = (
    "Boundary & default path",
    "boundary:",
    "default branch",
    "default else",
    "таблицы → BVA",
    "null",
    "empty",
    "inverted predicate",
)

_BAD_GOOD_MARKERS = (
    "BAD:",
    "GOOD:",
    "boundary: empty list",
)


class TestLogicReviewerBvaChecklist(unittest.TestCase):
    """logic_reviewer.md содержит обязательный блок BVA / default path."""

    def test_mandatory_bva_section(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("## Boundary & default path", content)
        lowered = content.lower()
        for marker in _BVA_MARKERS:
            self.assertIn(marker.lower(), lowered, f"missing marker: {marker}")

    def test_boundary_evidence_convention_documented(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(content, r"boundary:\s*\w")

    def test_process_order_tables_then_bva_then_trace(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        table_pos = content.find("## Truth / decision tables")
        bva_pos = content.find("## Boundary & default path")
        trace_pos = content.find("## Execution trace")
        process_pos = content.find("## Process")
        self.assertLess(table_pos, bva_pos)
        self.assertLess(bva_pos, trace_pos)
        self.assertIn("таблицы → BVA", content)
        process_block = content[process_pos:]
        bva_step = process_block.find("Boundary & default path")
        trace_step = process_block.find("Execution trace")
        self.assertLess(bva_step, trace_step)

    def test_if_else_without_truth_table_requires_default_branch(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("if_else", content)
        self.assertIn("без", content)
        self.assertIn("truth_table_required", content)
        self.assertIn("default branch", content.lower())

    def test_negative_and_positive_examples(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        for marker in _BAD_GOOD_MARKERS:
            self.assertIn(marker, content, f"missing example marker: {marker}")

    def test_quality_gate_includes_boundary_prefix(self):
        content = (AGENTS_DIR / "logic_reviewer.md").read_text(encoding="utf-8")
        gate = content.split("## Quality gate", 1)[-1]
        self.assertIn("boundary:", gate)


class TestConsolidatedReviewerBva(unittest.TestCase):
    def test_consolidated_documents_boundary_prefix(self):
        content = (AGENTS_DIR / "consolidated_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("boundary:", content)
        self.assertIn("Boundary & default path", content)


if __name__ == "__main__":
    unittest.main()
