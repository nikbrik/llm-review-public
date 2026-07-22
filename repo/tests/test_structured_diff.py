"""Structured diff: JSON/XML, schema, English enums, no Russian in JSON."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.git.diff_format import (
    CommitInfo,
    FileChange,
    build_structured_diff,
    normalize_file_status,
    parse_diff,
    structured_diff_contains_russian_markers,
    structured_diff_to_json,
    structured_diff_to_xml,
)
from llm_git_utils.run.input import (
    RAW_DIFF_JSON_FILENAME,
    RAW_DIFF_MD_FILENAME,
    write_review_input,
)
from prompt_templates.validators import validate_json_object

_SCHEMA = _REPO_ROOT / "target_docs" / "schemas" / "structured_diff.schema.json"
_FIXTURE = _REPO_ROOT / "tests" / "fixtures" / "review_input" / "sample_unified.diff"


class TestStructuredDiffBuild(unittest.TestCase):
    def setUp(self):
        self.files = parse_diff(_FIXTURE.read_text(encoding="utf-8"), max_lines_per_file=1000)
        self.commits = [
            CommitInfo("a" * 40, "abc1234", "Dev", "feat: order", "2025-01-01 12:00:00 +0000"),
        ]

    def test_normalize_file_status(self):
        self.assertEqual(normalize_file_status("MODIFIED"), "modified")
        self.assertEqual(normalize_file_status("ADDED"), "added")

    def test_fixture_round_trip_fields(self):
        data = build_structured_diff(self.commits, self.files)
        self.assertEqual(data["schema_version"], "1")
        self.assertEqual(len(data["files"]), 1)
        fc = data["files"][0]
        self.assertEqual(fc["path"], "src/OrderService.kt")
        self.assertEqual(fc["status"], "modified")
        self.assertEqual(fc["language"], "Kotlin")
        line_types = {ln["type"] for h in fc["hunks"] for ln in h["lines"]}
        self.assertTrue(line_types <= {"added", "removed", "context"})

    def test_no_russian_markers_in_json_blob(self):
        data = build_structured_diff(self.commits, self.files)
        self.assertEqual(structured_diff_contains_russian_markers(data), [])
        blob = structured_diff_to_json(data)
        self.assertNotIn("ДОБАВЛЕНО", blob)
        self.assertNotIn("УДАЛЕНО", blob)

    def test_json_serialization_is_compact_by_default(self):
        data = build_structured_diff(self.commits, self.files)
        blob = structured_diff_to_json(data)
        self.assertEqual(blob.count("\n"), 1)
        self.assertTrue(blob.startswith('{"schema_version":"1","commits":'))
        self.assertNotIn('"schema_version": "1"', blob)

    def test_json_serialization_can_be_pretty_printed(self):
        data = build_structured_diff(self.commits, self.files)
        blob = structured_diff_to_json(data, indent=2)
        self.assertGreater(blob.count("\n"), 1)
        self.assertIn('"schema_version": "1"', blob)

    def test_schema_validation(self):
        data = build_structured_diff(self.commits, self.files)
        errors = validate_json_object(data, _SCHEMA)
        self.assertEqual(errors, [], msg=str(errors))

    def test_xml_serialization(self):
        data = build_structured_diff(self.commits, self.files)
        xml = structured_diff_to_xml(data)
        self.assertIn('<file status="modified"', xml)
        self.assertIn('type="added"', xml)
        self.assertNotIn("ДОБАВЛЕНО", xml)


class TestWriteReviewInputDiffFormat(unittest.TestCase):
    def test_default_writes_json_only(self):
        commits = [CommitInfo("b" * 40, "bbb1111", "A", "subj", "2025-01-01")]
        files = [FileChange(path="x.py", status="MODIFIED", language="Python")]
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run"
            written = write_review_input(run, commits, files, [])
            self.assertEqual(written["raw_diff"].name, RAW_DIFF_JSON_FILENAME)
            self.assertFalse((run / "input" / RAW_DIFF_MD_FILENAME).exists())
            payload = json.loads((run / "input" / RAW_DIFF_JSON_FILENAME).read_text(encoding="utf-8"))
            self.assertEqual(payload["files"][0]["status"], "modified")

    def test_markdown_dual_write(self):
        commits = [CommitInfo("c" * 40, "ccc2222", "B", "fix", "2025-02-01")]
        files = [FileChange(path="a.kt", status="ADDED", language="Kotlin")]
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            write_review_input(run, commits, files, [], diff_format="markdown")
            self.assertTrue((run / "input" / RAW_DIFF_JSON_FILENAME).exists())
            self.assertTrue((run / "input" / RAW_DIFF_MD_FILENAME).exists())


if __name__ == "__main__":
    unittest.main()
