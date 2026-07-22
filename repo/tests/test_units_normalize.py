"""Тесты нормализации mapper/units_detailed.jsonl (diff-shaped → units.schema)."""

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

from llm_git_utils.run.state import finalize_step, gate_step, init_step_status
from llm_git_utils.run.units_normalize import (
    needs_units_normalization,
    normalize_unit_record,
    normalize_units_jsonl_file,
)
from prompt_templates.validators import validate_jsonl

_REPAIR_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "repair"
_SCHEMAS = _BUNDLE_ROOT / "schemas"


class TestUnitsNormalize(unittest.TestCase):
    def test_diff_shaped_record_needs_normalization(self):
        item = {
            "path": "Counter.kt",
            "status": "modified",
            "description": "invert check",
            "lines_added": 2,
        }
        self.assertTrue(needs_units_normalization(item))

    def test_normalize_maps_diff_fields_to_schema(self):
        item = {
            "path": "Counter.kt",
            "status": "modified",
            "change_type": "logic",
            "description": "invert empty check",
            "lines_added": 2,
            "lines_removed": 1,
        }
        out = normalize_unit_record(item, unit_id="U-001")
        self.assertEqual(out["file"], "Counter.kt")
        self.assertEqual(out["kind"], "logic")
        self.assertEqual(out["intent"], "invert empty check")
        self.assertIn("invert empty check", out["new_behavior"])
        self.assertGreaterEqual(len(out["expectations"]), 1)
        self.assertNotIn("path", out)
        self.assertNotIn("lines_added", out)

    def test_expand_raw_diff_files_array(self):
        wrapped = {
            "schema_version": "1",
            "commits": [],
            "files": [
                {
                    "path": "A.kt",
                    "status": "modified",
                    "description": "change a",
                    "lines_added": 1,
                    "lines_removed": 0,
                    "hunks": [],
                },
                {
                    "path": "B.kt",
                    "status": "added",
                    "description": "new b",
                    "lines_added": 10,
                    "lines_removed": 0,
                    "hunks": [],
                },
            ],
        }
        import json

        from llm_git_utils.run.units_normalize import normalize_units_jsonl_text

        new_text, changed = normalize_units_jsonl_text(json.dumps(wrapped) + "\n")
        self.assertGreater(changed, 0)
        self.assertIn('"file":"A.kt"', new_text)
        self.assertIn('"file":"B.kt"', new_text)
        self.assertIn('"unit_id":"U-000"', new_text)

    def test_diff_shaped_file_passes_mapper_gate_via_auto_normalize(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            target = mapper_dir / "units_detailed.jsonl"
            shutil.copy(_REPAIR_FIXTURES / "mapper_units_diff_shaped.jsonl", target)
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text("# scope\n", encoding="utf-8")

            errors_before = validate_jsonl(
                target, _SCHEMAS / "units_detailed.schema.json",
            )
            self.assertGreater(len(errors_before), 0)

            result = finalize_step(run_dir, "mapper")
            self.assertTrue(result.ok, result.errors)
            text = target.read_text(encoding="utf-8")
            self.assertIn('"unit_id":"U-000"', text)
            self.assertIn('"file":"Counter.kt"', text)
            self.assertNotIn('"path":', text)
            errors = validate_jsonl(target, _SCHEMAS / "units_detailed.schema.json")
            self.assertEqual(errors, [], [e.message for e in errors])


if __name__ == "__main__":
    unittest.main()
