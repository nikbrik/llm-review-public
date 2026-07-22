"""Tests for selective prosecutor/defender scope (PRIORITY_N)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.run.state import init_step_status, read_step_status
from llm_git_utils.run.selective_adversarial import (
    adversarial_scope_path,
    build_adversarial_scope,
    build_and_write_adversarial_scope,
    finding_in_adversarial_scope,
    mark_adversarial_steps_from_scope,
    sync_adversarial_scope_after_reviewers,
)


class TestFindingInScope(unittest.TestCase):
    def test_critical_severity_in_scope(self):
        self.assertTrue(
            finding_in_adversarial_scope({"severity": "critical", "finding_id": "F-1"}),
        )

    def test_info_only_out_of_scope_without_case(self):
        self.assertFalse(
            finding_in_adversarial_scope({"severity": "info", "finding_id": "F-1"}),
        )

    def test_case_prefix_in_evidence_in_scope(self):
        self.assertTrue(
            finding_in_adversarial_scope(
                {
                    "severity": "info",
                    "evidence": "case: a=true -> expected x, actual y",
                },
            ),
        )


class TestBuildScope(unittest.TestCase):
    def test_selective_scope_from_fixtures(self):
        logic = _WORKSPACE_ROOT / "repo/tests/fixtures/logic_tables/findings_inverted_flag.jsonl"
        scope = build_adversarial_scope([logic], mode="selective", min_severity="medium")
        self.assertEqual(scope.mode, "selective")
        self.assertGreater(len(scope.finding_ids), 0)

    def test_empty_scope_marks_steps_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "logic").mkdir()
            (run / "architecture").mkdir()
            (run / "meta").mkdir()
            (run / "logic" / "findings_logic.jsonl").write_text(
                json.dumps(
                    {
                        "finding_id": "F-LOW",
                        "unit_id": "U-1",
                        "agent": "logic_reviewer",
                        "title": "t",
                        "severity": "info",
                        "confidence": "low",
                        "expectation_broken": "e",
                        "mechanism": "m",
                        "evidence": "plain",
                        "status": "open",
                    },
                )
                + "\n",
                encoding="utf-8",
            )
            (run / "architecture" / "findings_arch.jsonl").write_text("", encoding="utf-8")
            init_step_status(run)
            build_and_write_adversarial_scope(run, mode="selective")
            mark_adversarial_steps_from_scope(run)
            statuses = read_step_status(run)
            self.assertEqual(statuses["prosecutor"], "skipped")
            self.assertEqual(statuses["defender"], "skipped")


class TestAutoScopeAfterArchitecture(unittest.TestCase):
    def test_sync_creates_scope_file(self):
        logic = _WORKSPACE_ROOT / "repo/tests/fixtures/logic_tables/findings_inverted_flag.jsonl"
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "logic").mkdir()
            (run / "architecture").mkdir()
            (run / "meta").mkdir()
            (run / "logic" / "findings_logic.jsonl").write_text(
                logic.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (run / "architecture" / "findings_arch.jsonl").write_text("", encoding="utf-8")
            path = sync_adversarial_scope_after_reviewers(run)
            self.assertIsNotNone(path)
            self.assertTrue(adversarial_scope_path(run).is_file())


if __name__ == "__main__":
    unittest.main()
