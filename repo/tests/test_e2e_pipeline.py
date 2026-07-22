"""Fixture-based E2E для multi-agent пайплайна без реального LLM (PRIORITY_D_E2E_PIPELINE_04)."""

from __future__ import annotations

import json
import os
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

from llm_git_utils.run.state import (
    STEP_ORDER,
    finalize_step,
    gate_step,
    init_step_status,
    is_pipeline_complete,
    read_step_status,
    resume_next_step,
    set_step_status,
    validate_step_schemas,
    write_step_status,
)
from prompt_templates.validators import (
    validate_json_object,
    validate_jsonl,
    validate_review_result_markdown,
)

_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "pipeline"
_LOGIC_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "logic_tables"
_SCHEMAS = _BUNDLE_ROOT / "schemas"


def _copy_fixture(name: str, dest: Path) -> None:
    shutil.copy2(_FIXTURES / name, dest)


def _populate_full_pipeline(run_dir: Path) -> None:
    """Симулировать успешный проход setup → judge с mock-артефактами."""
    input_dir = run_dir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    _copy_fixture("minimal_raw_diff.json", input_dir / "raw_diff.json")

    mapper_dir = run_dir / "mapper"
    mapper_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        _LOGIC_FIXTURES / "units_two_flags_inverted.jsonl",
        mapper_dir / "units_detailed.jsonl",
    )
    (mapper_dir / "crosslinks.json").write_text('{"U-001":[]}\n', encoding="utf-8")
    (mapper_dir / "review_scope.md").write_text(
        "# Review scope\n\nIntellect: U-001 truth_table_required (premium + newFeatureEnabled).\n",
        encoding="utf-8",
    )

    logic_dir = run_dir / "logic"
    logic_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        _LOGIC_FIXTURES / "findings_inverted_flag.jsonl",
        logic_dir / "findings_logic.jsonl",
    )

    arch_dir = run_dir / "architecture"
    arch_dir.mkdir(parents=True, exist_ok=True)
    (arch_dir / "findings_arch.jsonl").write_text("", encoding="utf-8")

    prosecutor_dir = run_dir / "prosecutor"
    prosecutor_dir.mkdir(parents=True, exist_ok=True)
    _copy_fixture("prosecution_cases.jsonl", prosecutor_dir / "prosecution_cases.jsonl")

    defender_dir = run_dir / "defender"
    defender_dir.mkdir(parents=True, exist_ok=True)
    _copy_fixture("defense_cases.jsonl", defender_dir / "defense_cases.jsonl")

    judge_dir = run_dir / "judge"
    judge_dir.mkdir(parents=True, exist_ok=True)
    _copy_fixture("review_result.md", judge_dir / "review_result.md")


class TestFixtureE2EPipeline(unittest.TestCase):
    """Полный проход gate/schema без вызова LLM."""

    def test_full_pipeline_all_steps_pass_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            _populate_full_pipeline(run_dir)

            for step in STEP_ORDER:
                result = finalize_step(run_dir, step, validate_schema=(step != "judge"))
                self.assertTrue(result.ok, f"step {step}: {result.errors}")

            self.assertTrue(is_pipeline_complete(run_dir))
            review_text = (run_dir / "judge" / "review_result.md").read_text(encoding="utf-8")
            md_errors = validate_review_result_markdown(review_text)
            self.assertEqual(md_errors, [], md_errors)

    def test_each_agent_output_validates_against_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            _populate_full_pipeline(run_dir)

            for step in ("mapper", "logic", "architecture", "prosecutor", "defender"):
                errors = validate_step_schemas(run_dir, step)
                self.assertEqual(errors, [], f"{step}: {errors}")

            findings_errors = validate_jsonl(
                run_dir / "logic" / "findings_logic.jsonl",
                _SCHEMAS / "findings.schema.json",
            )
            self.assertEqual(findings_errors, [], findings_errors)


class TestSchemaNegativeDrift(unittest.TestCase):
    """Negative cases: устаревшие enum и типы не проходят schema gates."""

    def test_candidate_status_rejected(self):
        invalid = {
            "finding_id": "F-X01",
            "unit_id": "U-001",
            "agent": "logic_reviewer",
            "title": "t",
            "severity": "major",
            "confidence": "high",
            "expectation_broken": "e",
            "mechanism": "m",
            "evidence": "ev",
            "status": "candidate",
        }
        errors = validate_json_object(invalid, _SCHEMAS / "findings.schema.json")
        self.assertGreater(len(errors), 0)

    def test_numeric_severity_rejected(self):
        invalid = {
            "finding_id": "F-X02",
            "unit_id": "U-001",
            "agent": "logic_reviewer",
            "title": "t",
            "severity": 9,
            "confidence": "high",
            "expectation_broken": "e",
            "mechanism": "m",
            "evidence": "ev",
            "status": "open",
        }
        errors = validate_json_object(invalid, _SCHEMAS / "findings.schema.json")
        self.assertGreater(len(errors), 0)

    def test_non_mapper_templates_must_not_reference_raw_diff_path(self):
        agents_dir = _BUNDLE_ROOT / "prompt_templates" / "agents"
        offenders = []
        for path in sorted(agents_dir.glob("*.md")):
            if path.name == "mapper.md":
                continue
            if "RAW_DIFF_PATH" in path.read_text(encoding="utf-8"):
                offenders.append(path.name)
        self.assertEqual(offenders, [], f"RAW_DIFF_PATH only allowed in mapper.md: {offenders}")


class TestResumeBehaviorE2E(unittest.TestCase):
    """Resume: skip done, retry failed/running, missing output → failed."""

    def test_running_step_is_resumed(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            statuses = {step: "done" for step in STEP_ORDER}
            statuses["defender"] = "running"
            write_step_status(run_dir, statuses)
            self.assertEqual(resume_next_step(run_dir), "defender")

    def test_missing_judge_output_marks_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            for step in STEP_ORDER[:-1]:
                set_step_status(run_dir, step, "done")
            result = finalize_step(run_dir, "judge")
            self.assertFalse(result.ok)
            self.assertEqual(read_step_status(run_dir)["judge"], "failed")

    def test_gate_without_finalize_keeps_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            _populate_full_pipeline(run_dir)
            result = gate_step(run_dir, "logic")
            self.assertTrue(result.ok)
            self.assertEqual(read_step_status(run_dir)["logic"], "pending")


@unittest.skipUnless(
    os.environ.get("RUN_GIT_SMOKE") == "1",
    "opt-in: set RUN_GIT_SMOKE=1 to run commit 8fe7310 smoke",
)
class TestOptInGitCommitSmoke(unittest.TestCase):
    """Опциональный smoke на фиксированный коммит (если доступен в истории)."""

    def test_commit_8fe7310_exists_when_opt_in(self):
        import subprocess

        result = subprocess.run(
            ["git", "cat-file", "-t", "8fe7310"],
            cwd=_WORKSPACE_ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            self.skipTest("commit 8fe7310 not available in this clone")
        self.assertEqual(result.stdout.strip(), "commit")


if __name__ == "__main__":
    unittest.main()
