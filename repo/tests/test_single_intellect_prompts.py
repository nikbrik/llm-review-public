"""Single-mode intellect prompts (PRIORITY S) and fragment expansion."""

import sys
import unittest
import re
from pathlib import Path

_BUNDLE_ROOT = Path(__file__).resolve().parents[2] / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import (  # noqa: E402
    list_presets,
    load_prompts,
    set_platform_resolution,
    set_preset,
)
from llm_git_utils.config.platform_rules import PlatformResolution  # noqa: E402


class TestSingleIntellectPrompts(unittest.TestCase):
    TARGET_PRESETS = ("arch", "attack", "regression", "semantic", "triage")

    def test_deep_recall_via_checks_not_bug_quota(self):
        set_preset("deep")
        prompts = load_prompts()
        body = prompts.get("02_HOWTO_BODY", "")
        blob = "\n".join(prompts.values()).lower()
        self.assertIn("hotspot", body.lower())
        self.assertIn("[fail]", blob)
        self.assertIn("[rejected]", blob)
        self.assertNotIn("[confirmed]", blob)
        self.assertNotIn("≥12", body)
        self.assertNotIn("10+ баг", blob)
        self.assertNotIn("найди 10", blob)

    def test_deep_phase2_fail_cannot_be_dropped_before_final(self):
        set_preset("deep")
        prompts = load_prompts()
        body = prompts.get("02_HOWTO_BODY", "").lower()
        output = prompts.get("07_OUTPUT_FORMAT", "").lower()
        self.assertIn("каждый `[fail]`", body)
        self.assertIn("для **каждого** `[fail]`", body)
        self.assertIn("не опровергнутые локальной контр-цитатой", body)
        self.assertIn("каждый `[fail]` из `phase2_verification.md`", body)
        self.assertIn("всех подтверждённых багов", output)

    def test_deep_pass_rejected_requires_local_evidence(self):
        set_preset("deep")
        body = load_prompts().get("02_HOWTO_BODY", "").lower()
        self.assertIn("pass/rejected без локального `evidence`", body)
        self.assertIn("pattern идентичен", body)
        self.assertIn("аналогично check-n", body)
        self.assertIn("не являются evidence", body)

    def test_deep_has_pairwise_and_intellect_blocks(self):
        set_preset("deep")
        prompts = load_prompts()
        what = prompts.get("05_KEY_WHAT_TO_LOOK", "")
        self.assertIn("pairwise", what.lower())
        self.assertIn("bva", what.lower())
        self.assertIn("execution trace", what.lower())
        self.assertIn("state transition", what.lower())

    def test_deep_expands_bug_patterns_fragment(self):
        set_preset("deep")
        prompts = load_prompts()
        what = prompts.get("05_KEY_WHAT_TO_LOOK", "")
        self.assertIn("Off-by-one", what)
        self.assertNotIn("{{FRAGMENT:", what)

    def test_deep_has_four_phases_in_howto(self):
        set_preset("deep")
        body = load_prompts().get("02_HOWTO_BODY", "")
        self.assertIn("ФАЗА 1", body)
        self.assertIn("ФАЗА 4", body)
        self.assertIn("guard-правила single mode", body.lower())

    def test_deep_no_semantic_expectations_workflow(self):
        set_preset("deep")
        prompts = load_prompts()
        blob = "\n".join(prompts.values()).lower()
        self.assertNotIn("семантические ожидания", blob)
        output = prompts.get("07_OUTPUT_FORMAT", "")
        self.assertNotIn("## ожидания после изменений", output.lower())
        self.assertIn("инвентаризация", blob)
        self.assertIn("типы", blob)

    def test_deep_includes_extreme_hardening(self):
        set_preset("deep")
        prompts = load_prompts()
        what = prompts.get("05_KEY_WHAT_TO_LOOK", "")
        body = prompts.get("02_HOWTO_BODY", "")
        blob = "\n".join(prompts.values())
        self.assertIn("actionAB()", what)
        self.assertIn("Доступ и entitlement", what)
        self.assertIn("НИКОГДА НЕ ПРОПУСКАЙ", what)
        self.assertIn("Self-check", body)
        self.assertNotIn("10 и более", blob.lower())

    def test_expect_has_pairwise_threshold(self):
        set_preset("expect")
        prompts = load_prompts()
        what = prompts.get("05_KEY_WHAT_TO_LOOK", "")
        self.assertIn("pairwise", what.lower())
        self.assertIn("4+", what)

    def test_verification_sop_and_access_blocker(self):
        for preset in ("expect", "deep"):
            set_preset(preset)
            blob = "\n".join(load_prompts().values()).lower()
            self.assertIn("check-<n>", blob, preset)
            self.assertIn("hypothesis:", blob, preset)
            self.assertIn("branch_true", blob, preset)
            self.assertIn("vq1", blob, preset)
            self.assertIn("blocker", blob, preset)
            self.assertIn("must not", blob, preset)
            self.assertIn("navigate без premium", blob, preset)

    def test_expect_behavioral_expectations_phase(self):
        set_preset("expect")
        blob = "\n".join(load_prompts().values()).lower()
        self.assertIn("поведенческие ожидания", blob)
        self.assertNotIn("семантические ожидания", blob)

    def test_new_presets_have_intent_phase0(self):
        for preset in ("deep", "expect", "debate"):
            set_preset(preset)
            blob = "\n".join(load_prompts().values()).lower()
            self.assertIn("phase0_intent", blob, preset)
            self.assertIn("намерение и цель", blob, preset)
            self.assertIn("[inferred]", blob, preset)

    def test_extreme_has_no_intent_phase0(self):
        set_preset("extreme")
        blob = "\n".join(load_prompts().values()).lower()
        self.assertNotIn("phase0_intent", blob)

    def test_deep_phase2_one_check_per_hotspot(self):
        set_preset("deep")
        body = load_prompts().get("02_HOWTO_BODY", "").lower()
        self.assertIn("check-n", body)
        self.assertIn("vq1", body)

    def test_access_branch_audit_fragment_expanded(self):
        for preset in ("expect", "deep"):
            set_preset(preset)
            blob = "\n".join(load_prompts().values()).lower()
            self.assertNotIn("{{fragment:access_branch_audit", blob, preset)
            self.assertIn("автоматическим багом", blob, preset)

    def test_expect_navigation_requires_two_traces(self):
        set_preset("expect")
        blob = load_prompts().get("05_KEY_WHAT_TO_LOOK", "").lower()
        blob += "\n".join(load_prompts().values()).lower()
        self.assertIn("два", blob)
        self.assertIn("vq1", blob)

    def test_all_presets_include_execution_guards(self):
        for preset in list_presets():
            set_preset(preset)
            blob = "\n".join(load_prompts().values()).lower()
            self.assertIn("guard-правила single mode", blob, preset)

    def test_presets_include_access_def_use_rules(self):
        for preset in ("expect", "debate", "deep"):
            set_preset(preset)
            blob = "\n".join(load_prompts().values()).lower()
            self.assertIn("def→use", blob, preset)
            self.assertIn("vq_use", blob, preset)
            self.assertIn("присваивание ≠ закрытие", blob, preset)

    def test_access_def_use_fragment_expanded(self):
        for preset in ("expect", "debate"):
            set_preset(preset)
            blob = "\n".join(load_prompts().values()).lower()
            self.assertNotIn("{{fragment:access_def_use", blob, preset)
            self.assertIn("vq_polar", blob, preset)

    def test_debate_prosecutor_cites_phase3_artifact(self):
        set_preset("debate")
        prompts = load_prompts()
        body = prompts.get("02_HOWTO_BODY", "")
        self.assertIn("артефакт", body.lower())

    def test_debate_reject_requires_concrete_counter_evidence(self):
        set_preset("debate")
        prompts = load_prompts()
        body = prompts.get("02_HOWTO_BODY", "").lower()
        output = prompts.get("07_OUTPUT_FORMAT", "").lower()
        self.assertIn("контр-ули", body)
        self.assertIn("допустимо только при локальной контр-улике", body)
        self.assertIn("file:line", body)
        self.assertIn("quote/trace", body)
        self.assertIn("неопределённость", body)
        self.assertIn("ручная проверка", body)
        self.assertIn("кандидаты phase3", output)

    def test_debate_early_exit_restricted_to_trivial_diff(self):
        set_preset("debate")
        prompts = load_prompts()
        body = prompts.get("02_HOWTO_BODY", "")
        role = prompts.get("01_KEY_REVIEWER_ROLE", "")
        output = prompts.get("07_OUTPUT_FORMAT", "")
        blob = "\n".join((role, body, output)).lower()
        self.assertIn("early exit", blob)
        self.assertIn("тривиаль", blob)
        self.assertIn("early exit запрещён", blob)
        self.assertIn("по всем", blob)

    def test_debate_phase3_includes_all_fail(self):
        set_preset("debate")
        body = load_prompts().get("02_HOWTO_BODY", "")
        self.assertIn("каждый", body.lower())
        self.assertIn("[fail]", body.lower())
        self.assertNotIn("3–5", body)
        self.assertNotIn("не раздувай до 3", body.lower())

    def test_debate_debate_covers_all_strong_candidates(self):
        set_preset("debate")
        body = load_prompts().get("02_HOWTO_BODY", "").lower()
        self.assertIn("каждому", body)
        self.assertIn("[fail]", body)
        self.assertIn("[uncertain]", body)
        self.assertNotIn("5–8", body)
        self.assertNotIn("top", body)

    def test_non_extreme_presets_use_compact_visual_report_format(self):
        for preset in [name for name in list_presets() if name != "extreme"]:
            set_preset(preset)
            output = load_prompts().get("07_OUTPUT_FORMAT", "")
            self.assertIn("Короткий визуальный формат", output, preset)
            self.assertIn("| Маркер | Поле | Значение |", output, preset)
            self.assertIn("✅", output, preset)
            self.assertIn("⚠️", output, preset)
            self.assertIn("❌", output, preset)
            self.assertIn("🟢", output, preset)

    def test_non_extreme_outputs_do_not_cap_findings_or_suspicions(self):
        cap_re = re.compile(
            r"максимум[^\n]*(?:баг|регресс|проблем|замечан|подозрен|пункт)",
            re.IGNORECASE,
        )
        for preset in [name for name in list_presets() if name != "extreme"]:
            set_preset(preset)
            output = load_prompts().get("07_OUTPUT_FORMAT", "")
            self.assertIsNone(cap_re.search(output), preset)
            self.assertRegex(
                output,
                r"(все|не отбрасывай).*(баг|регресс|проблем|подозрен|findings)",
                preset,
            )

    def test_target_presets_use_only_runtime_keys(self):
        expected = {
            "01_KEY_REVIEWER_ROLE",
            "02_HOWTO_BODY",
            "03_CONTEXT_DESCRIPTION",
            "04_KEY_RESTRICTIONS",
            "05_KEY_WHAT_TO_LOOK",
            "06_REVIEW_STRUCTURE",
            "07_OUTPUT_FORMAT",
        }
        templates_dir = _BUNDLE_ROOT / "prompt_templates"
        for preset in self.TARGET_PRESETS:
            raw = (templates_dir / f"{preset}.md").read_text(encoding="utf-8")
            keys = set(re.findall(r"^!!!\s+(\w+)", raw, flags=re.MULTILINE))
            self.assertEqual(keys, expected, preset)

    def test_target_presets_have_no_raw_kotlin_only_chunks(self):
        forbidden = [
            "Kotlin",
            "NPE",
            "nullable",
            "Moshi",
            "@Inject",
            "@JsonClass",
            "```kotlin",
            ".kt",
            "screenRouter",
            "navigateTo",
            ".lowercase()",
            ".uppercase()",
            "isNotEmpty()",
            "isNotBlank()",
        ]
        templates_dir = _BUNDLE_ROOT / "prompt_templates"
        for preset in self.TARGET_PRESETS:
            raw = (templates_dir / f"{preset}.md").read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, raw, f"{preset}: {token}")

    def test_target_presets_expand_ios_without_kotlin_only_chunks(self):
        forbidden = [
            "Kotlin",
            "Moshi",
            "@Inject",
            "@JsonClass",
            "```kotlin",
            "screenRouter",
        ]
        try:
            set_platform_resolution(PlatformResolution("ios", "test", "ios-ready check"))
            for preset in self.TARGET_PRESETS:
                set_preset(preset)
                blob = "\n".join(load_prompts().values())
                for token in forbidden:
                    self.assertNotIn(token, blob, f"{preset}: {token}")
                self.assertIn("Swift", blob, preset)
        finally:
            set_platform_resolution(None)

    def test_extreme_keeps_detailed_report_format(self):
        set_preset("extreme")
        output = load_prompts().get("07_OUTPUT_FORMAT", "")
        self.assertNotIn("Короткий визуальный формат", output)
        self.assertIn("Структура ответа", output)

    def test_deep_phase2_one_check_per_hotspot_not_quota_ten(self):
        from git_review_prompt import _render_single_mode_execution_footer

        text = "\n".join(_render_single_mode_execution_footer("deep")).lower()
        self.assertIn("phase2_verification.md", text)
        self.assertIn("check", text)
        self.assertNotIn("≥10", text)
        self.assertNotIn("10 проверок", text)


if __name__ == "__main__":
    unittest.main()
