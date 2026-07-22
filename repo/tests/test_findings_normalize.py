"""Тесты нормализации findings JSONL (review-shaped → findings.schema)."""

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

from llm_git_utils.run.findings_normalize import (
    normalize_finding_record,
    normalize_findings_jsonl_file,
    needs_findings_normalization,
)
from llm_git_utils.run.state import finalize_step, gate_step, init_step_status
from prompt_templates.validators import validate_jsonl

_REPAIR_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "repair"
_SCHEMAS = _BUNDLE_ROOT / "schemas"


class TestFindingsNormalize(unittest.TestCase):
    def test_review_shaped_record_needs_normalization(self):
        item = {
            "finding_id": "F-A001",
            "unit_id": "U-001",
            "category": "layer_boundary",
            "description": "ViewModel depends on Activity",
            "suggested_fix": "remove Activity",
            "severity": "major",
            "confidence": "high",
            "evidence": "VM.kt:1",
        }
        self.assertTrue(needs_findings_normalization(item))

    def test_normalize_maps_review_fields(self):
        item = {
            "finding_id": "F-A001",
            "unit_id": "U-002",
            "title": "Activity in ViewModel",
            "severity": "major",
            "confidence": "high",
            "category": "layer_boundary",
            "description": "ViewModel stores Activity reference.",
            "suggested_fix": "Use Application context.",
            "evidence": "ProfileViewModel.kt:14",
        }
        out = normalize_finding_record(item, default_agent="architecture_reviewer")
        self.assertEqual(out["agent"], "architecture_reviewer")
        self.assertEqual(out["status"], "open")
        self.assertIn("layer_boundary", out["expectation_broken"])
        self.assertIn("ViewModel stores Activity", out["mechanism"])
        self.assertIn("Application context", out["mechanism"])
        self.assertNotIn("category", out)
        self.assertNotIn("description", out)

    def test_review_shaped_arch_file_passes_gate_via_auto_normalize(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            arch_dir = run_dir / "architecture"
            arch_dir.mkdir(parents=True)
            target = arch_dir / "findings_arch.jsonl"
            shutil.copy(
                _REPAIR_FIXTURES / "arch_findings_review_shaped.jsonl",
                target,
            )

            result = finalize_step(run_dir, "architecture")
            self.assertTrue(result.ok, result.errors)
            text = target.read_text(encoding="utf-8")
            self.assertIn('"agent":"architecture_reviewer"', text)
            self.assertNotIn('"category"', text)
            self.assertNotIn('"description"', text)
            self.assertNotIn('"suggested_fix"', text)
            errors = validate_jsonl(target, _SCHEMAS / "findings.schema.json")
            self.assertEqual(errors, [], [e.message for e in errors])


if __name__ == "__main__":
    unittest.main()
