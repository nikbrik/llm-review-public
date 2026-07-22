"""Semantic gate for mapper and logic (multi)."""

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
from llm_git_utils.run.semantic_gate import (
    validate_logic_semantics,
    validate_mapper_semantics,
)

_LOGIC_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "logic_tables"


class TestMapperSemanticGate(unittest.TestCase):
    def test_two_flags_valid_unit_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            shutil.copy(
                _LOGIC_FIXTURES / "units_two_flags_inverted.jsonl",
                mapper_dir / "units_detailed.jsonl",
            )
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text(
                "U-001 truth_table_required\n", encoding="utf-8",
            )
            self.assertEqual(validate_mapper_semantics(run_dir), [])

    def test_missing_truth_table_tag_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            raw = (_LOGIC_FIXTURES / "units_two_flags_inverted.jsonl").read_text(
                encoding="utf-8",
            )
            broken = raw.replace("truth_table_required", "if_else")
            (mapper_dir / "units_detailed.jsonl").write_text(broken, encoding="utf-8")
            errors = validate_mapper_semantics(run_dir)
            self.assertTrue(any("truth_table_required" in e for e in errors))


class TestLogicSemanticGate(unittest.TestCase):
    def test_empty_findings_with_intellect_units_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            shutil.copy(
                _LOGIC_FIXTURES / "units_two_flags_inverted.jsonl",
                mapper_dir / "units_detailed.jsonl",
            )
            (run_dir / "logic").mkdir(parents=True)
            (run_dir / "logic" / "findings_logic.jsonl").write_text("", encoding="utf-8")
            errors = validate_logic_semantics(run_dir)
            self.assertTrue(any("empty but mapper" in e for e in errors))

    def test_findings_with_case_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            mapper_dir = run_dir / "mapper"
            logic_dir = run_dir / "logic"
            mapper_dir.mkdir(parents=True)
            logic_dir.mkdir(parents=True)
            shutil.copy(
                _LOGIC_FIXTURES / "units_two_flags_inverted.jsonl",
                mapper_dir / "units_detailed.jsonl",
            )
            shutil.copy(
                _LOGIC_FIXTURES / "findings_inverted_flag.jsonl",
                logic_dir / "findings_logic.jsonl",
            )
            self.assertEqual(validate_logic_semantics(run_dir), [])


class TestSemanticGateFinalize(unittest.TestCase):
    def test_finalize_mapper_runs_semantic_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            raw = (_LOGIC_FIXTURES / "units_two_flags_inverted.jsonl").read_text(
                encoding="utf-8",
            )
            (mapper_dir / "units_detailed.jsonl").write_text(
                raw.replace("truth_table_required", "if_else"),
                encoding="utf-8",
            )
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text("# scope\n", encoding="utf-8")
            result = finalize_step(run_dir, "mapper", validate_schema=False)
            self.assertFalse(result.ok)
            self.assertTrue(any("truth_table_required" in e for e in result.errors))

    def test_no_semantic_gate_skips_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            raw = (_LOGIC_FIXTURES / "units_two_flags_inverted.jsonl").read_text(
                encoding="utf-8",
            )
            (mapper_dir / "units_detailed.jsonl").write_text(
                raw.replace("truth_table_required", "if_else"),
                encoding="utf-8",
            )
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text("# scope\n", encoding="utf-8")
            broken = gate_step(
                run_dir,
                "mapper",
                validate_schema=False,
                validate_semantic=True,
            )
            self.assertFalse(broken.ok)
            ok = gate_step(
                run_dir,
                "mapper",
                validate_schema=False,
                validate_semantic=False,
            )
            self.assertTrue(ok.ok, ok.errors)


if __name__ == "__main__":
    unittest.main()
