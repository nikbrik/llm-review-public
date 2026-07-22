"""Platform rules overlay and iOS preset."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.config.platform_rules import (
    PlatformResolution,
    find_llm_review_config_dir,
    infer_platform_from_paths,
    read_platform_id,
    resolve_platform,
    set_runtime_platform_resolution,
    resolve_platform_rules_path,
)
from prompt_templates import PromptRegistry


class TestPlatformRulesResolution(unittest.TestCase):
    def tearDown(self):
        set_runtime_platform_resolution(None)

    def test_default_android_when_no_config(self):
        fragments = _BUNDLE_ROOT / "prompt_templates" / "fragments"
        path = resolve_platform_rules_path(fragments)
        self.assertEqual(path.name, "default.md")
        self.assertIn("platforms", str(path))

    def test_ios_via_platform_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".llm-review"
            config.mkdir()
            (config / "platform").write_text("ios\n", encoding="utf-8")
            fragments = _BUNDLE_ROOT / "prompt_templates" / "fragments"
            path = resolve_platform_rules_path(fragments, search_from=root)
            self.assertTrue(path.name == "ios.md")
            text = path.read_text(encoding="utf-8")
            self.assertIn("Swift", text)

    def test_full_overlay_platform_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".llm-review"
            (config / "fragments").mkdir(parents=True)
            custom = config / "fragments" / "platform_rules.md"
            custom.write_text("# Custom platform\n", encoding="utf-8")
            fragments = _BUNDLE_ROOT / "prompt_templates" / "fragments"
            path = resolve_platform_rules_path(fragments, search_from=root)
            self.assertEqual(path, custom)

    def test_registry_loads_default_platform_rules_fragment(self):
        registry = PromptRegistry()
        content = registry.load_fragment("platform_rules.md")
        self.assertIn("Clean Architecture", content)
        self.assertIn("Android", content)

    def test_registry_loads_ios_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".llm-review"
            config.mkdir()
            (config / "platform").write_text("ios", encoding="utf-8")
            registry = PromptRegistry(search_from=root)
            rendered = registry.load_fragment("platform_rules.md")
            self.assertIn("SwiftUI", rendered)

    def test_explicit_config_beats_auto_detect(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".llm-review"
            config.mkdir()
            (config / "platform").write_text("android\n", encoding="utf-8")
            resolution = resolve_platform(
                search_from=root,
                changed_paths=["Sources/App/CheckoutView.swift"],
            )
            self.assertEqual(resolution.platform_id, "android")
            self.assertEqual(resolution.source, "config")

    def test_swift_only_diff_resolves_ios(self):
        resolution = resolve_platform(changed_paths=["Sources/App/CheckoutView.swift"])
        self.assertEqual(resolution.platform_id, "ios")
        self.assertEqual(resolution.source, "auto_diff")

    def test_parsed_diff_beats_stale_runtime_and_run_config(self):
        set_runtime_platform_resolution(PlatformResolution("ios", "runtime", "previous run"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meta = root / "meta"
            meta.mkdir()
            (meta / "run_config.json").write_text(
                '{"platform_id":"ios","platform_source":"stale"}',
                encoding="utf-8",
            )
            resolution = resolve_platform(
                search_from=root,
                changed_paths=["app/src/main/kotlin/Foo.kt"],
            )
        self.assertEqual(resolution.platform_id, "android")
        self.assertEqual(resolution.source, "auto_diff")

    def test_mixed_tie_defaults_android(self):
        paths = [
            "shared/src/iosMain/resources/config.json",
            "app/src/main/kotlin/Foo.kt",
        ]
        inferred = infer_platform_from_paths(paths)
        self.assertIsNone(inferred)
        resolution = resolve_platform(changed_paths=paths)
        self.assertEqual(resolution.platform_id, "android")
        self.assertEqual(resolution.source, "default")

    def test_ios_main_kmp_path_resolves_ios(self):
        resolution = resolve_platform(changed_paths=["shared/src/iosMain/kotlin/AppRepository.kt"])
        self.assertEqual(resolution.platform_id, "ios")
        self.assertEqual(resolution.source, "auto_diff")

    def test_platform_restrictions_fragment_resolves_ios(self):
        resolution = resolve_platform(changed_paths=["Sources/App/CheckoutView.swift"])
        set_runtime_platform_resolution(resolution)
        registry = PromptRegistry()
        content = registry.load_fragment("platform_restrictions.md")
        self.assertIn("Swift", content)
        self.assertIn("MainActor", content)


if __name__ == "__main__":
    unittest.main()
