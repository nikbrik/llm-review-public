"""Unit tests for single prompt templates and fragments."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import (
    PromptRegistry,
    expand_fragments,
    get_prompt,
    load_prompts,
    render_template,
    set_preset,
)


class TestPromptRegistry(unittest.TestCase):
    def setUp(self):
        self.registry = PromptRegistry()

    def test_load_fragment_exists(self):
        for fragment_name in [
            "kotlin_rules.md",
            "android_architecture_rules.md",
            "verification_sop.md",
            "access_branch_audit.md",
            "access_def_use.md",
            "single_execution_guards.md",
            "review_trust_boundary.md",
            "structured_diff_reader.md",
            "single_intellect_core.md",
        ]:
            content = self.registry.load_fragment(fragment_name)
            self.assertIsInstance(content, str)
            self.assertTrue(len(content) > 0, f"Fragment '{fragment_name}' is empty")

    def test_load_fragment_nonexistent_raises(self):
        with self.assertRaises(FileNotFoundError) as ctx:
            self.registry.load_fragment("nonexistent_fragment.md")
        self.assertIn("verification_sop.md", ctx.exception.args[0])

    def test_all_static_fragment_placeholders_resolve(self):
        templates_dir = _BUNDLE_ROOT / "prompt_templates"
        pattern = re.compile(r"\{\{FRAGMENT:([^}]+)\}\}")
        seen: set[str] = set()
        for md_path in templates_dir.rglob("*.md"):
            for name in pattern.findall(md_path.read_text(encoding="utf-8")):
                name = name.strip()
                if name in seen:
                    continue
                seen.add(name)
                self.registry.load_fragment(name)


class TestPresetDiffFormatInstructions(unittest.TestCase):
    def test_expect_howto_no_obsolete_diff_markers(self):
        set_preset("expect")
        load_prompts()
        body = get_prompt("02_HOWTO_BODY")
        self.assertNotIn("УДАЛЕНО (строка", body)
        self.assertNotIn("ДОБАВЛЕНО (строка", body)
        self.assertIn("structured JSON", body)
        self.assertIn("type", body)


class TestRenderTemplate(unittest.TestCase):
    def test_basic_substitution(self):
        result = render_template("Hello {{NAME}}!", {"NAME": "World"})
        self.assertEqual(result, "Hello World!")

    def test_missing_variable_remains_untouched(self):
        result = render_template("Hello {{NAME}}!", {})
        self.assertEqual(result, "Hello {{NAME}}!")


class TestExpandFragments(unittest.TestCase):
    def test_fragment_include_replaced(self):
        registry = PromptRegistry()
        text = "Before\n{{FRAGMENT:review_trust_boundary.md}}\nAfter"
        expanded = expand_fragments(text, registry)
        self.assertNotIn("{{FRAGMENT:", expanded)
        self.assertIn("ЗАПРЕЩЕНО", expanded)
        self.assertTrue(expanded.startswith("Before"))


if __name__ == "__main__":
    unittest.main()
