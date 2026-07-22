"""Tests for generated Kotlin review lab scenarios."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_REVIEW_LAB_PATH = _WORKSPACE_ROOT / "repo" / "review_lab" / "review_lab.py"

spec = importlib.util.spec_from_file_location("review_lab_module", _REVIEW_LAB_PATH)
assert spec and spec.loader
review_lab = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = review_lab
spec.loader.exec_module(review_lab)


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout


class TestReviewLabScenarioManifest(unittest.TestCase):
    def test_android_kotlin_manifest_is_valid(self):
        scenario = review_lab.load_scenario("android_kotlin")
        self.assertEqual(scenario.id, "android_kotlin")
        self.assertEqual(scenario.base_branch, "main")
        ids = [case.id for case in scenario.cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("premium_inversion", ids)
        self.assertIn("flag_child_regression", ids)
        self.assertIn("merge_main_advanced_regression", ids)
        self.assertIn("merge_child_regression_after_parent_merge", ids)

    def test_project_branch_hierarchy_manifest_is_valid(self):
        scenario = review_lab.load_scenario("project_branch_hierarchy")
        self.assertEqual(scenario.id, "project_branch_hierarchy")
        self.assertEqual(scenario.base_branch, "master")
        review_ids = [case.id for case in scenario.cases if case.review]
        setup_ids = [case.id for case in scenario.cases if not case.review]
        self.assertIn("develop_foundation", review_ids)
        self.assertIn("bugfix_paywall_copy", review_ids)
        self.assertIn("tests_premium_router", review_ids)
        self.assertIn("feature_premium_regression_after_develop_merge", review_ids)
        self.assertIn("epic_premium_setup", setup_ids)
        self.assertIn("feature_cut", setup_ids)
        self.assertIn("develop_advance", setup_ids)

    def test_ios_swift_manifest_is_valid(self):
        scenario = review_lab.load_scenario("ios_swift")
        self.assertEqual(scenario.id, "ios_swift")
        self.assertEqual(scenario.base_branch, "main")
        ids = [case.id for case in scenario.cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("premium_inversion", ids)
        self.assertIn("feature_flag_fallback_regression", ids)
        self.assertIn("navigation_dismiss_target_regression", ids)
        self.assertIn("async_error_swallow", ids)

    def test_oracle_regexes_compile(self):
        for scenario_id in ("android_kotlin", "project_branch_hierarchy", "ios_swift"):
            scenario = review_lab.load_scenario(scenario_id)
            for case in scenario.cases:
                if not case.review or case.oracle_path is None:
                    continue
                oracle = json.loads(case.oracle_path.read_text(encoding="utf-8"))
                for group in ("expected_findings", "forbidden_findings"):
                    for finding in oracle.get(group, []):
                        for pattern in finding.get("must_match", []):
                            re.compile(pattern, re.IGNORECASE | re.MULTILINE)


class TestReviewLabBuild(unittest.TestCase):
    def test_build_creates_expected_branch_graph_and_files(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)

            branches = _git(repo, "branch", "--format=%(refname:short)").splitlines()
            self.assertIn("main", branches)
            self.assertIn("lab/access/premium-inversion", branches)
            self.assertIn("lab/access/flag-parent", branches)
            self.assertIn("lab/access/flag-child-regression", branches)
            self.assertIn("lab/access/flag-child-ok", branches)
            self.assertIn("lab/merge/main-advance", branches)
            self.assertIn("lab/merge/main-advanced-regression", branches)
            self.assertIn("lab/merge/parent-advanced", branches)
            self.assertIn("lab/merge/child-regression-after-parent-merge", branches)

            _git(repo, "checkout", "lab/access/premium-inversion")
            router = (
                repo
                / "app/src/main/kotlin/com/acme/access/PremiumRouter.kt"
            ).read_text(encoding="utf-8")
            self.assertIn("screenRouter.showPaywall(contentId)", router)
            self.assertIn("screenRouter.openPremiumContent(contentId)", router)

    def test_build_creates_merge_commits(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)

            main_merge = _git(
                repo,
                "rev-list",
                "--parents",
                "-n",
                "1",
                "lab/merge/main-advanced-regression",
            ).strip().split()
            parent_merge = _git(
                repo,
                "rev-list",
                "--parents",
                "-n",
                "1",
                "lab/merge/child-regression-after-parent-merge",
            ).strip().split()
            self.assertEqual(len(main_merge), 3)
            self.assertEqual(len(parent_merge), 3)

    def test_build_project_branch_hierarchy_graph(self):
        scenario = review_lab.load_scenario("project_branch_hierarchy")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)

            branches = _git(repo, "branch", "--format=%(refname:short)").splitlines()
            self.assertIn("master", branches)
            self.assertIn("develop", branches)
            self.assertIn("epic/premium", branches)
            self.assertIn("feature/premium-routing", branches)
            self.assertIn("bugfix/paywall-copy", branches)
            self.assertIn("tests/premium-router", branches)

            feature_merge = _git(
                repo,
                "rev-list",
                "--parents",
                "-n",
                "1",
                "feature/premium-routing",
            ).strip().split()
            self.assertEqual(len(feature_merge), 3)

            listed = review_lab.list_scenarios()
            self.assertIn("feature_premium_regression_after_develop_merge", listed)
            self.assertNotIn("feature_cut", listed)
            self.assertNotIn("develop_advance", listed)

    def test_build_ios_swift_graph_and_files(self):
        scenario = review_lab.load_scenario("ios_swift")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)

            branches = _git(repo, "branch", "--format=%(refname:short)").splitlines()
            self.assertIn("main", branches)
            self.assertIn("lab/access/premium-inversion", branches)
            self.assertIn("lab/navigation/dismiss-target-regression", branches)

            _git(repo, "checkout", "lab/access/premium-inversion")
            router = (repo / "Sources/AcmeApp/Access/PremiumRouter.swift").read_text(encoding="utf-8")
            self.assertIn("screenRouter.showPaywall(contentId)", router)
            self.assertFalse((repo / ".llm-review" / "platform").exists())

    def test_build_refuses_existing_repo_without_force(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            with self.assertRaises(review_lab.LabError):
                review_lab.build_scenario(scenario, lab_root=lab_root, force=False)


class TestReviewLabPrepare(unittest.TestCase):
    def test_prepare_single_fast_exposes_diff_paths(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            run_dir = repo / "artifacts" / "review_lab_prepare_light"
            got = review_lab.prepare_case(
                scenario,
                "premium_inversion",
                mode="single",
                lab_root=lab_root,
                run_dir=run_dir,
                fast=True,
            )

            self.assertEqual(got, run_dir.resolve())
            self.assertTrue((got / "manifest.md").is_file())
            paths = review_lab._raw_diff_paths(got)
            self.assertIn("app/src/main/kotlin/com/acme/access/PremiumRouter.kt", paths)

    def test_prepare_merge_case_excludes_merged_mainline_paths(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            run_dir = repo / "artifacts" / "review_lab_prepare_merge_main"
            got = review_lab.prepare_case(
                scenario,
                "merge_main_advanced_regression",
                mode="single",
                lab_root=lab_root,
                run_dir=run_dir,
                fast=True,
            )

            paths = set(review_lab._raw_diff_paths(got) or [])
            self.assertIn("app/src/main/kotlin/com/acme/access/PremiumRouter.kt", paths)
            self.assertNotIn("app/src/main/kotlin/com/acme/release/MainReleaseNotes.kt", paths)

    def test_prepare_merge_case_excludes_merged_parent_paths(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            run_dir = repo / "artifacts" / "review_lab_prepare_merge_parent"
            got = review_lab.prepare_case(
                scenario,
                "merge_child_regression_after_parent_merge",
                mode="single",
                lab_root=lab_root,
                run_dir=run_dir,
                fast=True,
            )

            paths = set(review_lab._raw_diff_paths(got) or [])
            self.assertIn("app/src/main/kotlin/com/acme/access/PremiumRouter.kt", paths)
            self.assertNotIn("app/src/main/kotlin/com/acme/access/PremiumAnalyticsTracker.kt", paths)

    def test_prepare_single_fast_creates_single_layout(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            run_dir = repo / "artifacts" / "review_lab_prepare_single"
            got = review_lab.prepare_case(
                scenario,
                "control_rename_only",
                mode="single",
                lab_root=lab_root,
                run_dir=run_dir,
                fast=True,
            )

            self.assertEqual(got, run_dir.resolve())
            self.assertTrue((got / "manifest.md").is_file())
            self.assertTrue((got / "meta" / "run_config.json").is_file())
            self.assertTrue((got / "review_artifacts").is_dir())
            self.assertTrue((got.parent / f"{got.name}.md").is_file())

    def test_prepare_ios_swift_fast_autodetects_platform(self):
        scenario = review_lab.load_scenario("ios_swift")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            run_dir = repo / "artifacts" / "review_lab_ios_prepare_single"
            got = review_lab.prepare_case(
                scenario,
                "premium_inversion",
                mode="single",
                lab_root=lab_root,
                run_dir=run_dir,
                fast=True,
            )

            paths = set(review_lab._raw_diff_paths(got) or [])
            self.assertIn("Sources/AcmeApp/Access/PremiumRouter.swift", paths)
            config = json.loads((got / "meta" / "run_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["platform_id"], "ios")
            self.assertEqual(config["platform_source"], "auto_diff")

    def test_prepare_project_hierarchy_auto_base_prefix_cases(self):
        scenario = review_lab.load_scenario("project_branch_hierarchy")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            cases = (
                (
                    "bugfix_paywall_copy",
                    "review_lab_hierarchy_bugfix",
                    "app/src/main/kotlin/com/acme/access/PaywallCopy.kt",
                    "bugfix/*",
                ),
                (
                    "tests_premium_router",
                    "review_lab_hierarchy_tests",
                    "app/src/test/kotlin/com/acme/access/PremiumRouterContractTest.kt",
                    "tests/*",
                ),
            )

            for case_id, run_name, expected_path, expected_pattern in cases:
                with self.subTest(case_id=case_id):
                    got = review_lab.prepare_case(
                        scenario,
                        case_id,
                        mode="single",
                        lab_root=lab_root,
                        run_dir=repo / "artifacts" / run_name,
                        fast=True,
                        auto_base=True,
                    )

                    paths = set(review_lab._raw_diff_paths(got) or [])
                    self.assertIn(expected_path, paths)
                    self.assertNotIn("app/src/main/kotlin/com/acme/develop/DevelopRiskPolicy.kt", paths)

                    config = json.loads((got / "meta" / "run_config.json").read_text(encoding="utf-8"))
                    self.assertEqual(config["git_base"], "epic/premium")
                    self.assertEqual(config["git_base_method"], "branch_hierarchy")
                    self.assertEqual(config["git_base_hierarchy_matched_pattern"], expected_pattern)

    def test_prepare_project_hierarchy_merge_excludes_merged_develop(self):
        scenario = review_lab.load_scenario("project_branch_hierarchy")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            got = review_lab.prepare_case(
                scenario,
                "feature_premium_regression_after_develop_merge",
                mode="single",
                lab_root=lab_root,
                run_dir=repo / "artifacts" / "review_lab_hierarchy_feature_merge",
                fast=True,
                auto_base=True,
            )

            paths = set(review_lab._raw_diff_paths(got) or [])
            self.assertIn("app/src/main/kotlin/com/acme/access/PremiumRouter.kt", paths)
            self.assertNotIn("app/src/main/kotlin/com/acme/develop/DevelopReleaseNotes.kt", paths)
            self.assertNotIn("app/src/main/kotlin/com/acme/develop/DevelopRiskPolicy.kt", paths)

            config = json.loads((got / "meta" / "run_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["git_base"], "develop")
            self.assertIn(
                config["git_base_method"],
                ("recent_merge_parent_branch", "branch_hierarchy"),
            )


class TestReviewLabEvaluate(unittest.TestCase):
    def test_evaluate_matches_expected_finding(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            judge = run_dir / "judge"
            judge.mkdir(parents=True)
            (judge / "review_result.md").write_text(
                "Premium users with isPremium=true are sent to paywall instead of content access.\n",
                encoding="utf-8",
            )

            result = review_lab.evaluate_case(
                scenario,
                "premium_inversion",
                run_dir=run_dir,
            )
            self.assertEqual(result["status"], "pass")
            self.assertEqual(len(result["matched_expected"]), 1)
            self.assertTrue((run_dir / "meta" / "review_lab_evaluation.json").is_file())
            self.assertTrue((run_dir / "meta" / "review_lab_evaluation.md").is_file())

    def test_evaluate_flags_forbidden_false_positive(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            judge = run_dir / "judge"
            judge.mkdir(parents=True)
            (judge / "review_result.md").write_text(
                "This rename is a bug: premium routing now breaks and paywall behavior is suspect.\n",
                encoding="utf-8",
            )

            result = review_lab.evaluate_case(
                scenario,
                "control_rename_only",
                run_dir=run_dir,
            )
            self.assertEqual(result["status"], "review_needed")
            self.assertEqual(len(result["forbidden_present"]), 1)

    def test_evaluate_checks_raw_diff_include_exclude_paths(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            input_dir = run_dir / "input"
            input_dir.mkdir(parents=True)
            (input_dir / "raw_diff.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1",
                        "commits": [],
                        "files": [
                            {
                                "path": "app/src/main/kotlin/com/acme/release/MainReleaseNotes.kt",
                                "status": "ADDED",
                                "hunks": [],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = review_lab.evaluate_case(
                scenario,
                "merge_main_advance",
                run_dir=run_dir,
            )
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["diff_status"], "pass")
            self.assertEqual(result["diff_missing_paths"], [])
            self.assertEqual(result["diff_forbidden_paths"], [])

    def test_evaluate_diff_failure_is_not_hidden_by_missing_review_output(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            input_dir = run_dir / "input"
            input_dir.mkdir(parents=True)
            (input_dir / "raw_diff.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1",
                        "commits": [],
                        "files": [
                            {
                                "path": "app/src/main/kotlin/com/acme/access/PremiumRouter.kt",
                                "status": "MODIFIED",
                                "hunks": [],
                            },
                            {
                                "path": "app/src/main/kotlin/com/acme/release/MainReleaseNotes.kt",
                                "status": "ADDED",
                                "hunks": [],
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = review_lab.evaluate_case(
                scenario,
                "merge_main_advanced_regression",
                run_dir=run_dir,
            )
            self.assertEqual(result["status"], "diff_failed")
            self.assertEqual(result["diff_status"], "failed")
            self.assertEqual(
                result["diff_forbidden_paths"],
                ["app/src/main/kotlin/com/acme/release/MainReleaseNotes.kt"],
            )


class TestReviewLabDiagnose(unittest.TestCase):
    @patch.object(review_lab, "build_scenario")
    @patch.object(review_lab, "prepare_case")
    @patch.object(review_lab, "evaluate_case")
    def test_diagnose_runs_modes_and_base_policies(
        self,
        mock_evaluate,
        mock_prepare,
        mock_build,
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            mock_build.return_value = repo

            case = review_lab.LabCase(
                id="case",
                branch="branch",
                parent="main",
                start="main",
                tags=("smoke",),
                oracle_path=root / "oracle.json",
                commits=({"overlay": "files"},),
            )
            scenario = review_lab.Scenario(
                id="scenario",
                title="Scenario",
                base_branch="main",
                target_repo="target",
                source_dir=root,
                cases=(case,),
            )

            def fake_prepare(*_args, run_dir, **_kwargs):
                run_dir.mkdir(parents=True, exist_ok=True)
                return run_dir.resolve()

            def fake_evaluate(_scenario, _case_id, *, run_dir):
                failed = "auto" in run_dir.parts
                return {
                    "status": "diff_failed" if failed else "pass",
                    "diff_status": "failed" if failed else "pass",
                }

            mock_prepare.side_effect = fake_prepare
            mock_evaluate.side_effect = fake_evaluate

            result = review_lab.run_diagnose(
                scenario,
                modes=("single",),
                tags=(),
                base_policies=("explicit", "auto"),
                lab_root=root / ".review-lab",
                fast=True,
                force_build=True,
                preset="expect",
            )

            self.assertEqual(result["summary"]["runs"], 2)
            self.assertEqual(result["summary"]["failures"], 1)
            self.assertEqual(result["failures"][0]["base_policy"], "auto")
            self.assertEqual(result["failures"][0]["mode"], "single")
            self.assertEqual(mock_prepare.call_count, 2)
            self.assertEqual(mock_evaluate.call_count, 2)


class TestReviewLabAutoBaseDiagnostic(unittest.TestCase):
    def test_auto_base_handles_merge_parent_cases(self):
        scenario = review_lab.load_scenario("android_kotlin")
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            repo = review_lab.build_scenario(scenario, lab_root=lab_root, force=True)
            cases = (
                (
                    "merge_main_advanced_regression",
                    "review_lab_auto_base_merge_main",
                    "app/src/main/kotlin/com/acme/access/PremiumRouter.kt",
                    "app/src/main/kotlin/com/acme/release/MainReleaseNotes.kt",
                ),
                (
                    "merge_child_regression_after_parent_merge",
                    "review_lab_auto_base_merge_parent",
                    "app/src/main/kotlin/com/acme/access/PremiumRouter.kt",
                    "app/src/main/kotlin/com/acme/access/PremiumAnalyticsTracker.kt",
                ),
            )

            for case_id, run_name, expected_path, forbidden_path in cases:
                with self.subTest(case_id=case_id):
                    run_dir = repo / "artifacts" / run_name
                    got = review_lab.prepare_case(
                        scenario,
                        case_id,
                        mode="single",
                        lab_root=lab_root,
                        run_dir=run_dir,
                        fast=True,
                        auto_base=True,
                    )

                    paths = set(review_lab._raw_diff_paths(got) or [])
                    self.assertIn(expected_path, paths)
                    self.assertNotIn(forbidden_path, paths)

    def test_base_branch_cache_does_not_leak_between_lab_repos(self):
        bundle_root = _WORKSPACE_ROOT / "llm_auto_review"
        if str(bundle_root) not in sys.path:
            sys.path.insert(0, str(bundle_root))
        from llm_git_utils.git.sources import resolve_base_branch

        android = review_lab.load_scenario("android_kotlin")
        ios = review_lab.load_scenario("ios_swift")
        old_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            lab_root = Path(tmp) / ".review-lab"
            android_repo = review_lab.build_scenario(android, lab_root=lab_root, force=True)
            ios_repo = review_lab.build_scenario(ios, lab_root=lab_root, force=True)
            try:
                _git(android_repo, "checkout", "lab/access/premium-inversion")
                os.chdir(android_repo)
                android_resolution = resolve_base_branch()

                _git(ios_repo, "checkout", "lab/access/premium-inversion")
                os.chdir(ios_repo)
                ios_resolution = resolve_base_branch()
            finally:
                os.chdir(old_cwd)

        self.assertEqual(android_resolution.base_branch, "main")
        self.assertEqual(ios_resolution.base_branch, "main")


if __name__ == "__main__":
    unittest.main()
