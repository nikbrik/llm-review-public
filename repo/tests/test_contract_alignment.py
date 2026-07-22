"""Тесты канонического выравнивания prompt/output contracts (PRIORITY_B_CONTRACT_ALIGNMENT_04)."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import PromptRegistry
from prompt_templates.validators import (
    CANONICAL_REVIEW_RESULT_HEADINGS,
    validate_json_object,
    validate_jsonl,
)

SCHEMAS_DIR = _BUNDLE_ROOT / "schemas"
AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
FRAGMENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "fragments"

_JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)


def _extract_json_examples(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    items: list[dict] = []
    for block in _JSON_BLOCK_RE.findall(text):
        stripped = block.strip()
        if not stripped:
            continue
        items.append(json.loads(stripped))
    return items


def _headings_in_order(text: str, headings: list[str]) -> bool:
    positions = [text.find(h) for h in headings]
    if any(p < 0 for p in positions):
        return False
    return positions == sorted(positions)


class TestAgentTemplateExamplesMatchSchemas(unittest.TestCase):
    """Примеры JSON в agent templates и fragments проходят JSON Schema."""

    def test_mapper_units_and_crosslinks_examples(self):
        examples = _extract_json_examples(AGENTS_DIR / "mapper.md")
        self.assertGreaterEqual(len(examples), 2)

        units_schema = SCHEMAS_DIR / "units_detailed.schema.json"
        crosslinks_schema = SCHEMAS_DIR / "crosslinks.schema.json"

        units_examples = [e for e in examples if "unit_id" in e]
        crosslinks_examples = [e for e in examples if "unit_id" not in e]

        for item in units_examples:
            errors = validate_json_object(item, units_schema)
            self.assertEqual(errors, [], f"units example invalid: {errors}")

        for item in crosslinks_examples:
            errors = validate_json_object(item, crosslinks_schema)
            self.assertEqual(errors, [], f"crosslinks example invalid: {errors}")

    def test_logic_and_architecture_findings_examples(self):
        findings_schema = SCHEMAS_DIR / "findings.schema.json"
        for name in ("logic_reviewer.md", "architecture_reviewer.md"):
            examples = _extract_json_examples(AGENTS_DIR / name)
            self.assertGreaterEqual(len(examples), 1, f"{name} must have JSON example")
            for item in examples:
                if "finding_id" not in item:
                    continue
                errors = validate_json_object(item, findings_schema)
                self.assertEqual(errors, [], f"{name} finding example invalid: {errors}")

    def test_prosecutor_and_defender_case_examples(self):
        cases_schema = SCHEMAS_DIR / "cases.schema.json"
        for name in ("prosecutor.md", "defender.md"):
            examples = _extract_json_examples(AGENTS_DIR / name)
            self.assertGreaterEqual(len(examples), 1, f"{name} must have JSON example")
            for item in examples:
                errors = validate_jsonl_from_object(item, cases_schema)
                self.assertEqual(errors, [], f"{name} case example invalid: {errors}")

    def test_output_contracts_fragment_examples(self):
        """Примеры в output_contracts.md согласованы со schemas."""
        path = FRAGMENTS_DIR / "output_contracts.md"
        examples = _extract_json_examples(path)
        self.assertGreaterEqual(len(examples), 3)

        units_schema = SCHEMAS_DIR / "units_detailed.schema.json"
        findings_schema = SCHEMAS_DIR / "findings.schema.json"
        cases_schema = SCHEMAS_DIR / "cases.schema.json"

        for item in examples:
            if "unit_id" in item and "kind" in item:
                errors = validate_json_object(item, units_schema)
                self.assertEqual(errors, [], f"units fragment example: {errors}")
            elif "finding_id" in item and "agent" in item:
                errors = validate_json_object(item, findings_schema)
                self.assertEqual(errors, [], f"findings fragment example: {errors}")
            elif "position" in item:
                errors = validate_jsonl_from_object(item, cases_schema)
                self.assertEqual(errors, [], f"cases fragment example: {errors}")


def validate_jsonl_from_object(item: dict, schema_path: Path) -> list:
    """Пишет один объект во временный JSONL и валидирует."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
    ) as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")
        tmp_path = f.name
    try:
        return validate_jsonl(tmp_path, schema_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


class TestCanonicalEnums(unittest.TestCase):
    """Неканонические enum-значения отклоняются схемой."""

    def test_findings_reject_obsolete_candidate_status(self):
        findings_schema = SCHEMAS_DIR / "findings.schema.json"
        invalid = {
            "finding_id": "F-001",
            "unit_id": "U-001",
            "agent": "logic_reviewer",
            "title": "Test",
            "severity": "major",
            "confidence": "high",
            "expectation_broken": "exp",
            "mechanism": "mech",
            "evidence": "evid",
            "status": "candidate",
        }
        errors = validate_json_object(invalid, findings_schema)
        self.assertGreater(len(errors), 0)

    def test_findings_reject_numeric_confidence(self):
        findings_schema = SCHEMAS_DIR / "findings.schema.json"
        invalid = {
            "finding_id": "F-001",
            "unit_id": "U-001",
            "agent": "logic_reviewer",
            "title": "Test",
            "severity": "major",
            "confidence": 8,
            "expectation_broken": "exp",
            "mechanism": "mech",
            "evidence": "evid",
            "status": "open",
        }
        errors = validate_json_object(invalid, findings_schema)
        self.assertGreater(len(errors), 0)

    def test_units_reject_unknown_kind(self):
        units_schema = SCHEMAS_DIR / "units_detailed.schema.json"
        invalid = {
            "unit_id": "U-001",
            "file": "X.kt",
            "kind": "architecture",
            "intent": "i",
            "old_behavior": "old",
            "new_behavior": "new",
            "expectations": ["e"],
        }
        errors = validate_json_object(invalid, units_schema)
        self.assertGreater(len(errors), 0)

    def test_meta_unit_kind_valid(self):
        units_schema = SCHEMAS_DIR / "units_detailed.schema.json"
        meta = {
            "unit_id": "U-000",
            "file": "__meta__",
            "kind": "meta",
            "intent": "PR overview",
            "old_behavior": "n/a",
            "new_behavior": "n/a",
            "expectations": ["review completes"],
        }
        errors = validate_json_object(meta, units_schema)
        self.assertEqual(errors, [])


class TestReviewResultStructureAlignment(unittest.TestCase):
    """Порядок секций review_result.md согласован между judge и документацией."""

    def test_judge_template_headings_order(self):
        text = PromptRegistry().load("judge")
        # Verdict table ссылается на заголовки раньше примера — проверяем только example block
        md_blocks = re.findall(r"```markdown\s*\n(.*?)\n```", text, re.DOTALL)
        self.assertGreaterEqual(len(md_blocks), 1)
        self.assertTrue(
            _headings_in_order(md_blocks[0], CANONICAL_REVIEW_RESULT_HEADINGS),
            "judge.md markdown example must list review_result sections in canonical order",
        )

    def test_output_contracts_headings_order(self):
        text = (FRAGMENTS_DIR / "output_contracts.md").read_text(encoding="utf-8")
        section = text.split("## 5. `judge/review_result.md`", 1)[-1]
        self.assertTrue(
            _headings_in_order(section, CANONICAL_REVIEW_RESULT_HEADINGS),
            "output_contracts.md section 5 must match canonical headings",
        )

    def test_arch_doc_headings_order(self):
        arch_path = _REPO_ROOT / "multiagents_review_arch.md"
        text = arch_path.read_text(encoding="utf-8")
        section_start = text.find("## 5. `review_result.md`")
        self.assertGreater(section_start, 0)
        section = text[section_start:section_start + 800]
        self.assertTrue(
            _headings_in_order(section, CANONICAL_REVIEW_RESULT_HEADINGS),
            "multiagents_review_arch.md must match canonical headings",
        )


class TestCrosslinksSchemaExists(unittest.TestCase):
    def test_crosslinks_schema_file(self):
        path = SCHEMAS_DIR / "crosslinks.schema.json"
        self.assertTrue(path.exists())
        schema = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(schema.get("type"), "object")


if __name__ == "__main__":
    unittest.main()
