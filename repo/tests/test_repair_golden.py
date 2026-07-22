"""Golden-тесты repair loop: broken JSONL → gate fail → repaired → gate OK (PRIORITY J2)."""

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
from prompt_templates.validators import validate_jsonl

_SCHEMAS = _BUNDLE_ROOT / "schemas"

_REPAIR_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "repair"


class TestRepairGoldenMapper(unittest.TestCase):
    def test_broken_units_fail_gate_repaired_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)

            shutil.copy(
                _REPAIR_FIXTURES / "mapper_units_extra_field.jsonl",
                mapper_dir / "units_detailed.jsonl",
            )
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text("# scope\n", encoding="utf-8")

            target = mapper_dir / "units_detailed.jsonl"
            errors_before = validate_jsonl(
                target, _SCHEMAS / "units_detailed.schema.json",
            )
            self.assertGreater(len(errors_before), 0)

            result = finalize_step(run_dir, "mapper")
            self.assertTrue(result.ok, result.errors)
            errors_after = validate_jsonl(
                target, _SCHEMAS / "units_detailed.schema.json",
            )
            self.assertEqual(errors_after, [], [e.message for e in errors_after])


class TestRepairGoldenLogic(unittest.TestCase):
    def test_broken_findings_fail_gate_repaired_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            logic_dir = run_dir / "logic"
            logic_dir.mkdir(parents=True)

            shutil.copy(
                _REPAIR_FIXTURES / "logic_findings_extra_field.jsonl",
                logic_dir / "findings_logic.jsonl",
            )

            result = finalize_step(run_dir, "logic")
            self.assertTrue(result.ok, result.errors)
            errors_after = validate_jsonl(
                logic_dir / "findings_logic.jsonl",
                _SCHEMAS / "findings.schema.json",
            )
            self.assertEqual(errors_after, [], [e.message for e in errors_after])
            self.assertNotIn("extra_field", (logic_dir / "findings_logic.jsonl").read_text())


if __name__ == "__main__":
    unittest.main()
