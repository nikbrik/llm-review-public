"""Тесты runtime state: run directory, step_status, schema gates (PRIORITY_C_06)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.run.input import ensure_pr_description_stub
from llm_git_utils.run.state import (
    STEP_ORDER,
    ReviewRunLayout,
    artifacts_peer_result_path,
    canonical_artifacts_run_path,
    check_required_outputs,
    create_run_directory,
    default_single_output_rel,
    ensure_single_run_layout,
    finalize_step,
    gate_step,
    init_step_status,
    is_single_run_directory_name,
    read_step_status,
    resume_next_step,
    set_step_status,
    validate_step_schemas,
    write_step_status,
)

_FIXTURES = _REPO_ROOT / "tests" / "fixtures" / "logic_tables"


class TestRunDirectoryLayout(unittest.TestCase):
    def test_create_run_directory_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts = Path(tmp) / "artifacts"
            run_dir = create_run_directory(artifacts, timestamp="20990101_120000")
            self.assertTrue(run_dir.name.startswith("review_"))
            peer = artifacts_peer_result_path(run_dir)
            self.assertTrue(peer.is_file(), peer)
            self.assertEqual(peer.name, "review_20990101_120000.md")
            for sub in ("input", "mapper", "logic", "meta", "logs"):
                self.assertTrue((run_dir / sub).is_dir(), sub)
            self.assertTrue((run_dir / "meta" / "run_config.json").is_file())
            self.assertTrue((run_dir / "meta" / "step_status.json").is_file())
            config = json.loads((run_dir / "meta" / "run_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config.get("mode"), "multi")
            self.assertEqual(config.get("pipeline"), "multi")
            statuses = read_step_status(run_dir)
            self.assertEqual(set(statuses.keys()), set(STEP_ORDER))
            self.assertTrue(all(v == "pending" for v in statuses.values()))


class TestCanonicalArtifactsPath(unittest.TestCase):
    def test_review_dir_at_cwd_root_moves_under_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            got = canonical_artifacts_run_path(
                base / "review_20260523_125700",
                cwd=base,
            )
            self.assertEqual(
                got,
                (base / "artifacts" / "review_20260523_125700").resolve(),
            )

    def test_old_run_dir_at_cwd_root_becomes_artifacts_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            got = canonical_artifacts_run_path(
                base / "run_20260523_125700",
                cwd=base,
            )
            self.assertEqual(
                got,
                (base / "artifacts" / "review_20260523_125700").resolve(),
            )

    def test_old_run_under_artifacts_normalizes_to_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            old_run = base / "artifacts" / "run_20260523_125700"
            expected = (base / "artifacts" / "review_20260523_125700").resolve()
            self.assertEqual(
                canonical_artifacts_run_path(old_run, cwd=base),
                expected,
            )

    def test_custom_path_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            custom = base / "out" / "my_review"
            self.assertEqual(
                canonical_artifacts_run_path(custom, cwd=base),
                custom.resolve(),
            )


class TestSingleRunLayout(unittest.TestCase):
    def test_default_single_output_rel(self):
        rel = default_single_output_rel(split_phases=True, timestamp="20990101_120000")
        self.assertEqual(rel, "artifacts/review_20990101_120000/")
        monolith = default_single_output_rel(split_phases=False, timestamp="20990101_120000")
        self.assertEqual(monolith, "artifacts/review_20990101_120000/prompt.md")

    def test_is_single_run_directory_name_canonical(self):
        self.assertTrue(is_single_run_directory_name("review_20260523_125700"))
        self.assertFalse(is_single_run_directory_name("run_20260523_125700"))

    def test_is_run_directory_name_old_run_stem(self):
        from llm_git_utils.run.state import is_run_directory_name

        self.assertTrue(is_run_directory_name("run_20260523_125700"))
        self.assertFalse(is_run_directory_name("review_20260523_125700"))

    def test_artifacts_peer_result_path(self):
        run_dir = Path("/tmp/artifacts/review_20260523_125700")
        peer = artifacts_peer_result_path(run_dir)
        self.assertEqual(peer, Path("/tmp/artifacts/review_20260523_125700.md"))

    def test_review_run_layout_for_single(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "artifacts" / "review_20990101_120000"
            ensure_single_run_layout(run_dir)
            layout = ReviewRunLayout.for_single(run_dir)
            self.assertEqual(layout.pipeline, "single")
            self.assertTrue(layout.meta_dir.is_dir())
            self.assertTrue(layout.artifacts_dir.is_dir())
            self.assertEqual(layout.result_path.name, "review_result.md")
            self.assertEqual(layout.peer_result_path.name, "review_20990101_120000.md")
            self.assertEqual(layout.index_path.name, "manifest.md")

    def test_review_run_layout_for_multi(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "artifacts" / "review_20990101_120000"
            run_dir.mkdir(parents=True)
            layout = ReviewRunLayout.for_multi(run_dir, pipeline="light")
            self.assertEqual(layout.pipeline, "light")
            self.assertEqual(layout.index_path.name, "step_status.json")
            self.assertEqual(
                layout.result_path.resolve(),
                (run_dir / "judge" / "review_result.md").resolve(),
            )


class TestStepStatus(unittest.TestCase):
    def test_set_and_read_statuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            set_step_status(run_dir, "mapper", "running")
            write_step_status(run_dir, {"logic": "done"})
            statuses = read_step_status(run_dir)
            self.assertEqual(statuses["mapper"], "running")
            self.assertEqual(statuses["logic"], "done")
            self.assertEqual(statuses["architecture"], "pending")

    def test_invalid_status_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            with self.assertRaises(ValueError):
                set_step_status(run_dir, "mapper", "unknown")


class TestOutputGates(unittest.TestCase):
    def test_missing_output_marks_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            result = finalize_step(run_dir, "mapper")
            self.assertFalse(result.ok)
            self.assertTrue(any("missing" in e for e in result.errors))
            self.assertEqual(read_step_status(run_dir)["mapper"], "failed")

    def test_setup_done_with_raw_diff_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            input_dir = run_dir / "input"
            input_dir.mkdir(parents=True)
            (input_dir / "raw_diff.json").write_text("{}", encoding="utf-8")
            result = finalize_step(run_dir, "setup", validate_schema=False)
            self.assertTrue(result.ok)
            self.assertEqual(read_step_status(run_dir)["setup"], "done")

    def test_mapper_gate_with_valid_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            units_src = _FIXTURES / "units_single_condition.jsonl"
            (mapper_dir / "units_detailed.jsonl").write_text(
                units_src.read_text(encoding="utf-8"), encoding="utf-8",
            )
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text(
                "# scope\nU-002 if_else\n", encoding="utf-8",
            )
            schema_errors = validate_step_schemas(run_dir, "mapper")
            self.assertEqual(schema_errors, [], schema_errors)
            result = finalize_step(run_dir, "mapper")
            self.assertTrue(result.ok, result.errors)
            self.assertEqual(read_step_status(run_dir)["mapper"], "done")


class TestResume(unittest.TestCase):
    def test_resume_after_partial_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            statuses = {step: "done" for step in STEP_ORDER}
            statuses["prosecutor"] = "failed"
            statuses["defender"] = "pending"
            write_step_status(run_dir, statuses)
            self.assertEqual(resume_next_step(run_dir), "prosecutor")

    def test_resume_skips_done_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            statuses = {step: "pending" for step in STEP_ORDER}
            statuses["setup"] = "done"
            statuses["mapper"] = "done"
            write_step_status(run_dir, statuses)
            self.assertEqual(resume_next_step(run_dir), "logic")


class TestPrDescriptionStub(unittest.TestCase):
    def test_stub_created_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            p1 = ensure_pr_description_stub(run_dir)
            p1.write_text("custom\n", encoding="utf-8")
            p2 = ensure_pr_description_stub(run_dir)
            self.assertEqual(p2.read_text(encoding="utf-8"), "custom\n")


class TestGateStepWithoutFinalize(unittest.TestCase):
    def test_gate_step_reports_errors_without_status_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            result = gate_step(run_dir, "judge")
            self.assertFalse(result.ok)
            self.assertEqual(read_step_status(run_dir)["judge"], "pending")


class TestSemanticGateImport(unittest.TestCase):
    def test_setup_gate_skips_semantic_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            input_dir = run_dir / "input"
            input_dir.mkdir(parents=True)
            (input_dir / "raw_diff.json").write_text("{}", encoding="utf-8")
            with patch(
                "llm_git_utils.run.semantic_gate.validate_step_semantics",
            ) as mock_sem:
                result = gate_step(
                    run_dir,
                    "setup",
                    validate_schema=False,
                    validate_semantic=True,
                )
                mock_sem.assert_not_called()
            self.assertTrue(result.ok, result.errors)

    def test_mapper_gate_reports_missing_semantic_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            init_step_status(run_dir)
            mapper_dir = run_dir / "mapper"
            mapper_dir.mkdir(parents=True)
            units_src = _FIXTURES / "units_single_condition.jsonl"
            (mapper_dir / "units_detailed.jsonl").write_text(
                units_src.read_text(encoding="utf-8"), encoding="utf-8",
            )
            (mapper_dir / "crosslinks.json").write_text("{}\n", encoding="utf-8")
            (mapper_dir / "review_scope.md").write_text("# scope\n", encoding="utf-8")
            import builtins

            real_import = builtins.__import__

            def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
                if name == "llm_git_utils.run.semantic_gate" or (
                    fromlist and "validate_step_semantics" in fromlist
                ):
                    raise ModuleNotFoundError(name)
                return real_import(name, globals, locals, fromlist, level)

            with patch("builtins.__import__", side_effect=guarded_import):
                # Сброс кэша, чтобы gate_step снова выполнил import.
                sys.modules.pop("llm_git_utils.run.semantic_gate", None)
                result = gate_step(
                    run_dir,
                    "mapper",
                    validate_schema=False,
                    validate_semantic=True,
                )
            self.assertFalse(result.ok)
        self.assertTrue(
            any("run/semantic_gate.py" in e for e in result.errors),
            result.errors,
        )


if __name__ == "__main__":
    unittest.main()
