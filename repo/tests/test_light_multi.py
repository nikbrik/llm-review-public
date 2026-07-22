"""Light-multi profile tests (PRIORITY_G1)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = (
    _WORKSPACE_ROOT
    / "experiments"
    / "multi_light"
    / "llm_auto_review_multi"
)

AGENTS_DIR = _BUNDLE_ROOT / "prompt_templates" / "agents"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "light_multi"


def _run_experiment_python(code: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_BUNDLE_ROOT)
    return subprocess.run(
        [sys.executable, "-c", code],
        text=True,
        capture_output=True,
        check=True,
        env=env,
    )


class TestLightStepOrder(unittest.TestCase):
    def test_light_order(self):
        result = _run_experiment_python(
            "import json\n"
            "from llm_git_utils.run.state import LIGHT_STEP_ORDER, step_order_for_mode\n"
            "print(json.dumps([list(step_order_for_mode('light')), list(LIGHT_STEP_ORDER)]))\n"
        )
        order, constant = json.loads(result.stdout)
        self.assertEqual(order, constant)

    def test_create_run_directory_light_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _run_experiment_python(
                "import json\n"
                "from pathlib import Path\n"
                "from llm_git_utils.run.state import create_run_directory, read_step_status\n"
                f"run_dir = create_run_directory(Path({str(Path(tmp) / 'artifacts')!r}), "
                "timestamp='20990101_120000', pipeline_mode='light')\n"
                "config = json.loads((run_dir / 'meta' / 'run_config.json').read_text(encoding='utf-8'))\n"
                "print(json.dumps({'statuses': read_step_status(run_dir), 'mode': config.get('mode')}))\n"
            )
            data = json.loads(result.stdout)
            statuses = data["statuses"]
            light_order = ("setup", "mapper", "consolidated")
            self.assertEqual(set(statuses.keys()), set(light_order))
            self.assertEqual(data["mode"], "light")


class TestConsolidatedTemplate(unittest.TestCase):
    def test_template_exists(self):
        content = (AGENTS_DIR / "consolidated_reviewer.md").read_text(encoding="utf-8")
        self.assertIn("consolidated/findings.jsonl", content)
        self.assertIn("judge/review_result.md", content)

    def test_registry_loads_consolidated(self):
        result = _run_experiment_python(
            "import json\n"
            "from prompt_templates import PromptRegistry\n"
            "print(json.dumps(PromptRegistry().list_keys()))\n"
        )
        self.assertIn("consolidated_reviewer", json.loads(result.stdout))

    def test_experiment_agent_prompt_uses_run_config_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "meta").mkdir(parents=True)
            (run_dir / "meta" / "run_config.json").write_text(
                json.dumps(
                    {
                        "platform_id": "ios",
                        "platform_source": "auto_diff",
                        "platform_reason": "Swift diff paths dominate: Sources/App/View.swift",
                    }
                ),
                encoding="utf-8",
            )
            code = (
                "from pathlib import Path\n"
                "from prompt_templates import render_agent_prompt\n"
                f"print(render_agent_prompt('architecture_reviewer', Path({str(run_dir)!r}), inject_feedback=False))\n"
            )
            result = _run_experiment_python(code)
        self.assertIn("iOS / Swift", result.stdout)
        self.assertIn("MainActor", result.stdout)
        self.assertNotIn("Kotlin / Android — типовые баг-паттерны", result.stdout)


class TestConsolidatedGate(unittest.TestCase):
    def test_fixture_findings_pass_schema(self):
        result = _run_experiment_python(
            "import json\n"
            "from pathlib import Path\n"
            "from prompt_templates.validators import validate_jsonl\n"
            f"errors = validate_jsonl(Path({str(FIXTURES / 'findings.jsonl')!r}), "
            f"Path({str(_BUNDLE_ROOT / 'schemas' / 'findings.schema.json')!r}))\n"
            "print(json.dumps(errors))\n"
        )
        self.assertEqual(json.loads(result.stdout), [])

    def test_gate_consolidated_with_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            for sub in ("consolidated", "judge", "meta"):
                (run_dir / sub).mkdir()
            (run_dir / "consolidated" / "findings.jsonl").write_text(
                FIXTURES.joinpath("findings.jsonl").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (run_dir / "judge" / "review_result.md").write_text(
                FIXTURES.joinpath("review_result.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            result = _run_experiment_python(
                "import json\n"
                "from pathlib import Path\n"
                "from llm_git_utils.run.state import gate_step\n"
                f"result = gate_step(Path({str(run_dir)!r}), 'consolidated')\n"
                "print(json.dumps({'ok': result.ok, 'errors': result.errors}))\n"
            )
            data = json.loads(result.stdout)
            self.assertTrue(data["ok"], data["errors"])


if __name__ == "__main__":
    unittest.main()
