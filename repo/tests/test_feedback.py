"""Tests for feedback.jsonl contract (PRIORITY_E4)."""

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

from prompt_templates.validators import validate_jsonl, validate_json_object

SCHEMA = _BUNDLE_ROOT / "schemas" / "feedback.schema.json"
EXAMPLE = _WORKSPACE_ROOT / ".llm-review.example" / "meta" / "feedback.jsonl.example"


class TestFeedbackSchema(unittest.TestCase):
    def test_example_file_validates(self):
        errors = validate_jsonl(EXAMPLE, SCHEMA)
        self.assertEqual(errors, [])

    def test_reject_missing_verdict(self):
        invalid = {
            "finding_id": "F-L001",
            "timestamp": "2026-05-22T12:00:00Z",
        }
        errors = validate_json_object(invalid, SCHEMA)
        self.assertGreater(len(errors), 0)

    def test_accept_all_verdict_enums(self):
        for verdict in ("accepted", "false_positive", "wontfix"):
            item = {
                "finding_id": "F-L001",
                "verdict": verdict,
                "timestamp": "2026-05-22T12:00:00Z",
            }
            self.assertEqual(validate_json_object(item, SCHEMA), [], verdict)


if __name__ == "__main__":
    unittest.main()
