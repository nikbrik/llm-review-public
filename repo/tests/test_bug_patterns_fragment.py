"""Regression tests for platform bug-pattern fragments (PRIORITY_P6)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
FRAGMENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "fragments"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.config.platform_rules import (
    BUG_PATTERNS_FRAGMENT,
    BUG_PATTERNS_IOS,
    BUG_PATTERNS_KOTLIN,
    resolve_platform,
    resolve_bug_patterns_path,
    resolve_fragment_path,
)
from prompt_templates import PromptRegistry, expand_fragments, get_prompt, load_prompts, set_platform_resolution, set_preset


class TestBugPatternsFragments(unittest.TestCase):
    def tearDown(self):
        set_platform_resolution(None)

    def test_bundle_fragments_exist(self):
        kotlin = FRAGMENTS_DIR / BUG_PATTERNS_KOTLIN
        ios = FRAGMENTS_DIR / BUG_PATTERNS_IOS
        self.assertTrue(kotlin.is_file())
        self.assertTrue(ios.is_file())
        ktext = kotlin.read_text(encoding="utf-8")
        self.assertGreaterEqual(ktext.count("| "), 15)
        self.assertIn("GlobalScope", ktext)
        self.assertIn("BAD:", ktext)
        self.assertIn("GOOD:", ktext)

    def test_default_resolves_kotlin_patterns(self):
        path = resolve_bug_patterns_path(FRAGMENTS_DIR)
        self.assertEqual(path.name, BUG_PATTERNS_KOTLIN)

    def test_ios_platform_resolves_ios_patterns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".llm-review"
            config.mkdir()
            (config / "platform").write_text("ios\n", encoding="utf-8")
            path = resolve_bug_patterns_path(FRAGMENTS_DIR, search_from=root)
            self.assertEqual(path.name, BUG_PATTERNS_IOS)
            self.assertIn("MainActor", path.read_text(encoding="utf-8"))

    def test_swift_diff_resolves_ios_patterns_without_config(self):
        resolution = resolve_platform(changed_paths=["Sources/App/CheckoutView.swift"])
        set_platform_resolution(resolution)
        path = resolve_bug_patterns_path(FRAGMENTS_DIR)
        self.assertEqual(path.name, BUG_PATTERNS_IOS)

    def test_full_overlay_bug_patterns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".llm-review"
            (config / "fragments").mkdir(parents=True)
            custom = config / "fragments" / BUG_PATTERNS_FRAGMENT
            custom.write_text("# Custom bug patterns\n", encoding="utf-8")
            path = resolve_bug_patterns_path(FRAGMENTS_DIR, search_from=root)
            self.assertEqual(path, custom)

    def test_resolve_fragment_virtual_name(self):
        path = resolve_fragment_path(FRAGMENTS_DIR, BUG_PATTERNS_FRAGMENT)
        self.assertEqual(path.name, BUG_PATTERNS_KOTLIN)

    def test_load_fragment_via_registry(self):
        registry = PromptRegistry()
        content = registry.load_fragment(BUG_PATTERNS_FRAGMENT)
        self.assertIn("viewModelScope", content)

    def test_bug_patterns_placeholder_renders_coroutine_pattern(self):
        registry = PromptRegistry()
        rendered = expand_fragments("{{FRAGMENT:bug_patterns.md}}", registry)
        self.assertIn("GlobalScope", rendered)
        self.assertIn("pattern:", rendered)
        self.assertNotIn("{{FRAGMENT:", rendered)

    def test_single_intellect_core_includes_bug_patterns(self):
        content = (
            _BUNDLE_ROOT / "prompt_templates" / "fragments" / "single_intellect_core.md"
        ).read_text(encoding="utf-8")
        self.assertIn("bug_patterns.md", content)

    def test_expand_fragments_bug_patterns_placeholder(self):
        registry = PromptRegistry()
        text = "{{FRAGMENT:bug_patterns.md}}"
        expanded = expand_fragments(text, registry)
        self.assertNotIn("{{FRAGMENT:", expanded)
        self.assertIn("типовые баг-паттерны", expanded.lower())

    def test_swift_rendered_prompt_uses_ios_restrictions_and_patterns(self):
        set_preset("expect")
        set_platform_resolution(resolve_platform(changed_paths=["Sources/App/CheckoutView.swift"]))
        load_prompts()
        prompt = "\n".join(get_prompt(key) for key in ("01_KEY_REVIEWER_ROLE", "04_KEY_RESTRICTIONS", "05_KEY_WHAT_TO_LOOK"))
        self.assertIn("iOS / Swift", prompt)
        self.assertIn("MainActor", prompt)
        self.assertIn("optional handling", prompt)
        self.assertNotIn("Kotlin null-контроль", prompt)
        self.assertNotIn("ЗАПРЕЩЕНО проверять NPE", prompt)
        self.assertNotIn("Kotlin / Android — типовые баг-паттерны", prompt)

    def test_android_rendered_prompt_keeps_kotlin_restrictions(self):
        set_preset("expect")
        set_platform_resolution(resolve_platform(changed_paths=["app/src/main/kotlin/Foo.kt"]))
        load_prompts()
        prompt = "\n".join(get_prompt(key) for key in ("01_KEY_REVIEWER_ROLE", "04_KEY_RESTRICTIONS"))
        self.assertIn("Android / Kotlin", prompt)
        self.assertIn("NPE/null/nullable", prompt)


if __name__ == "__main__":
    unittest.main()
