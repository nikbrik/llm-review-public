"""Тесты сжатия длинного вывода gate."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.run.state import format_gate_errors_for_display
from prompt_templates.validators import validate_json_object

_SCHEMAS = _BUNDLE_ROOT / "schemas"


class TestGateErrorDisplay(unittest.TestCase):
    def test_summarize_many_units_errors(self):
        units = [
            f"mapper/units_detailed.jsonl line {(i // 14) + 1}: error #{i}"
            for i in range(42)
        ]
        out = format_gate_errors_for_display(units, limit=12)
        self.assertLess(len(out), len(units))
        self.assertTrue(any("suppressed" in line or "schema error" in line for line in out))

    def test_crosslinks_value_pattern_without_jsonschema(self):
        data = {"U-001": ["U-9999"]}
        errs = validate_json_object(data, _SCHEMAS / "crosslinks.schema.json")
        self.assertTrue(any("pattern" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
