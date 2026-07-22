"""Тесты нормализации prosecution/defense JSONL (findings-shaped → cases.schema)."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.run.cases_normalize import (
    normalize_cases_jsonl_file,
    normalize_prosecution_record,
    needs_cases_normalization,
)
from llm_git_utils.run.state import finalize_step, gate_step, init_step_status
from prompt_templates.validators import validate_jsonl

_REPAIR_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "repair"
_SCHEMAS = _BUNDLE_ROOT / "schemas"


class TestCasesNormalize(unittest.TestCase):
    def test_findings_shaped_record_needs_normalization(self):
        item = {
            "case_id": "F-L001",
            "title": "x",
            "severity": "major",
            "mechanism": "m",
            "evidence": "e",
        }
        self.assertTrue(needs_cases_normalization(item, "prosecution"))

    def test_normalize_prosecution_maps_fields(self):
        item = {
            "case_id": "F-L001",
            "title": "Premium bug",
            "severity": "critical",
            "confidence": "high",
            "mechanism": "row broken",
            "evidence": "case: a=1 -> expected x, actual y",
            "impact": "users blocked",
        }
        out = normalize_prosecution_record(item)
        self.assertEqual(out["finding_id"], "F-L001")
        self.assertEqual(out["position"], "prosecution")
        self.assertIn("Premium bug", out["argument"])
        self.assertIn("case:", out["argument"])
        self.assertEqual(out["updated_severity"], "critical")
        self.assertEqual(out["updated_confidence"], "high")

    def test_findings_shaped_file_passes_gate_via_auto_normalize(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            prosecutor_dir = run_dir / "prosecutor"
            prosecutor_dir.mkdir(parents=True)
            target = prosecutor_dir / "prosecution_cases.jsonl"
            shutil.copy(
                _REPAIR_FIXTURES / "prosecutor_cases_findings_shaped.jsonl",
                target,
            )

            result = finalize_step(run_dir, "prosecutor")
            self.assertTrue(result.ok, result.errors)
            text = target.read_text(encoding="utf-8")
            self.assertIn('"position":"prosecution"', text)
            self.assertNotIn("case_id", text)
            errors = validate_jsonl(target, _SCHEMAS / "cases.schema.json")
            self.assertEqual(errors, [], [e.message for e in errors])


if __name__ == "__main__":
    unittest.main()
