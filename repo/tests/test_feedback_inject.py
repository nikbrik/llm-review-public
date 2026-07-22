"""Tests for feedback v2 inject in prompts (PRIORITY_E5)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.config.feedback import (
    filter_calibration_entries,
    format_known_false_positives,
    merge_feedback_entries,
    read_feedback_entries,
    FeedbackEntry,
)
from prompt_templates import render_agent_prompt


class TestFeedbackMerge(unittest.TestCase):
    def test_merge_dedup_by_finding_id_newer_timestamp(self):
        older = FeedbackEntry("F-1", "false_positive", "2026-05-20T10:00:00Z", "old")
        newer = FeedbackEntry("F-1", "wontfix", "2026-05-22T10:00:00Z", "new")
        merged = merge_feedback_entries([older, newer])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].verdict, "wontfix")
        self.assertEqual(merged[0].comment, "new")

    def test_filter_calibration_excludes_accepted(self):
        entries = [
            FeedbackEntry("F-1", "accepted", "2026-05-22T12:00:00Z"),
            FeedbackEntry("F-2", "false_positive", "2026-05-22T12:00:00Z"),
        ]
        out = filter_calibration_entries(entries)
        self.assertEqual([e.finding_id for e in out], ["F-2"])


class TestFeedbackInjectRender(unittest.TestCase):
    def test_defender_prompt_contains_fp_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            overlay = root / ".llm-review" / "meta"
            overlay.mkdir(parents=True)
            (overlay / "feedback.jsonl").write_text(
                '{"finding_id":"F-X99","verdict":"false_positive",'
                '"comment":"not a bug: naming only","timestamp":"2026-05-22T15:00:00Z"}\n',
                encoding="utf-8",
            )
            run = root / "artifacts" / "run_test"
            for sub in (
                "input",
                "mapper",
                "logic",
                "architecture",
                "prosecutor",
                "defender",
                "judge",
                "meta",
            ):
                (run / sub).mkdir(parents=True)

            rendered = render_agent_prompt("defender", run, inject_feedback=True)
            self.assertIn("F-X99", rendered)
            self.assertIn("not a bug: naming only", rendered)
            self.assertIn("Known false positives", rendered)

    def test_no_inject_feedback_leaves_block_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            overlay = root / ".llm-review" / "meta"
            overlay.mkdir(parents=True)
            (overlay / "feedback.jsonl").write_text(
                '{"finding_id":"F-X99","verdict":"false_positive",'
                '"comment":"hidden","timestamp":"2026-05-22T15:00:00Z"}\n',
                encoding="utf-8",
            )
            run = root / "artifacts" / "run_test"
            (run / "input").mkdir(parents=True)

            rendered = render_agent_prompt("defender", run, inject_feedback=False)
            self.assertNotIn("Known false positives", rendered)
            self.assertNotIn("hidden", rendered)


if __name__ == "__main__":
    unittest.main()
