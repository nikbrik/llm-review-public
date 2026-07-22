"""Dynamic single-mode preset discovery."""

import sys
import tempfile
import unittest
import re
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

import prompt_templates as pt  # noqa: E402
from prompt_templates import (  # noqa: E402
    PRESET_ALIASES,
    REMOVED_PRESET_ALIASES,
    get_default_preset,
    list_presets,
    load_prompts,
    removed_preset_replacement,
    resolve_preset,
    set_preset,
)


def _preset_text(name: str) -> str:
    return "\n".join(
        [
            f"!!! 01_KEY_REVIEWER_ROLE\nПресет **{name}**.",
            "!!! 02_HOWTO_BODY\nФаза 1: запиши `phase1_scan.md`.",
            "!!! 07_OUTPUT_FORMAT\nКороткий итог.",
            "",
        ]
    )


class TestPresetNames(unittest.TestCase):
    def tearDown(self):
        default = get_default_preset()
        if default is not None:
            set_preset(default)
        load_prompts()

    def test_active_presets_are_discovered_from_files(self):
        templates = _BUNDLE_ROOT / "prompt_templates"
        stems = {path.stem for path in templates.glob("*.md")}
        self.assertEqual(stems, set(list_presets()))
        self.assertIn("attack", stems)
        self.assertIn("semantic", stems)
        self.assertFalse((templates / "adversarial.md").exists())
        self.assertFalse((templates / "base.md").exists())
        self.assertTrue((_WORKSPACE_ROOT / "repo" / "prompt_templates_archive" / "semantic.md").exists())
        self.assertTrue((_WORKSPACE_ROOT / "repo" / "prompt_templates_archive" / "adversarial.md").exists())

    def test_list_presets_uses_default_marker_first(self):
        templates = _BUNDLE_ROOT / "prompt_templates"
        stems = sorted(path.stem for path in templates.glob("*.md"))
        default = get_default_preset()
        self.assertEqual(default, "deep")
        self.assertIn(default, stems)
        self.assertEqual(
            list_presets(),
            [default] + [stem for stem in stems if stem != default],
        )

    def test_no_builtin_aliases_or_removed_name_hints(self):
        self.assertEqual(PRESET_ALIASES, {})
        self.assertEqual(REMOVED_PRESET_ALIASES, {})
        self.assertEqual(resolve_preset("adversarial"), "adversarial")
        self.assertEqual(resolve_preset("Prompt-Mode"), "prompt_mode")
        self.assertIsNone(removed_preset_replacement("expectations"))

    def test_single_presets_only_use_runtime_platform_fragments(self):
        allowed = {
            "{{FRAGMENT:platform_restrictions.md}}",
            "{{FRAGMENT:bug_patterns.md}}",
        }
        for stem in list_presets():
            raw = (_BUNDLE_ROOT / "prompt_templates" / f"{stem}.md").read_text(encoding="utf-8")
            placeholders = {
                part
                for part in re.findall(r"\{\{FRAGMENT:[^}]+\}\}", raw)
            }
            self.assertLessEqual(placeholders, allowed, stem)

    def test_set_preset_loads_active_files(self):
        for preset in list_presets():
            set_preset(preset)
            prompts = load_prompts()
            self.assertTrue(prompts.get("01_KEY_REVIEWER_ROLE", "").strip(), preset)
            self.assertNotIn("{{FRAGMENT:", "\n".join(prompts.values()), preset)

    def test_dynamic_discovery_accepts_arbitrary_template_names(self):
        old_dir = pt.TEMPLATES_DIR
        old_active = pt._active_preset  # noqa: SLF001
        old_cache = pt._prompts_cache  # noqa: SLF001
        old_missing = pt._missing_keys_after_load  # noqa: SLF001
        with tempfile.TemporaryDirectory() as tmp:
            try:
                tmp_dir = Path(tmp)
                (tmp_dir / "alpha.md").write_text(_preset_text("alpha"), encoding="utf-8")
                (tmp_dir / "new-mode.md").write_text(_preset_text("new-mode"), encoding="utf-8")
                (tmp_dir / "zeta.md").write_text(_preset_text("zeta"), encoding="utf-8")
                (tmp_dir / ".default_preset").write_text("zeta\n", encoding="utf-8")
                pt.TEMPLATES_DIR = tmp_dir
                pt._active_preset = None  # noqa: SLF001
                pt._prompts_cache = {}  # noqa: SLF001
                pt._missing_keys_after_load = []  # noqa: SLF001

                self.assertEqual(list_presets(), ["zeta", "alpha", "new-mode"])
                self.assertEqual(get_default_preset(), "zeta")
                set_preset("alpha")
                self.assertIn("alpha", load_prompts()["01_KEY_REVIEWER_ROLE"])
                set_preset("new_mode")
                self.assertIn("new-mode", load_prompts()["01_KEY_REVIEWER_ROLE"])
            finally:
                pt.TEMPLATES_DIR = old_dir
                pt._active_preset = old_active  # noqa: SLF001
                pt._prompts_cache = old_cache  # noqa: SLF001
                pt._missing_keys_after_load = old_missing  # noqa: SLF001

    def test_invalid_default_marker_falls_back_to_first_template(self):
        old_dir = pt.TEMPLATES_DIR
        old_active = pt._active_preset  # noqa: SLF001
        old_cache = pt._prompts_cache  # noqa: SLF001
        old_missing = pt._missing_keys_after_load  # noqa: SLF001
        with tempfile.TemporaryDirectory() as tmp:
            try:
                tmp_dir = Path(tmp)
                (tmp_dir / "alpha.md").write_text(_preset_text("alpha"), encoding="utf-8")
                (tmp_dir / "zeta.md").write_text(_preset_text("zeta"), encoding="utf-8")
                (tmp_dir / ".default_preset").write_text("missing\n", encoding="utf-8")
                pt.TEMPLATES_DIR = tmp_dir
                pt._active_preset = None  # noqa: SLF001
                pt._prompts_cache = {}  # noqa: SLF001
                pt._missing_keys_after_load = []  # noqa: SLF001

                self.assertEqual(get_default_preset(), "alpha")
                self.assertEqual(list_presets(), ["alpha", "zeta"])
            finally:
                pt.TEMPLATES_DIR = old_dir
                pt._active_preset = old_active  # noqa: SLF001
                pt._prompts_cache = old_cache  # noqa: SLF001
                pt._missing_keys_after_load = old_missing  # noqa: SLF001

if __name__ == "__main__":
    unittest.main()
