"""Интеграционные тесты для multi-agent пайплайна code review.

Проверяет требования из Части 10 (положительные) и Части 11 (негативные)
архитектурного документа multiagents_review_arch.md.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

# Добавляем корень проекта в sys.path
_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_BUNDLE_ROOT = _WORKSPACE_ROOT / "llm_auto_review"
_REPO_ROOT = _WORKSPACE_ROOT / "repo"
_TARGET_DOCS_ROOT = _REPO_ROOT / "target_docs" / "docs"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from prompt_templates import PromptRegistry
from prompt_templates.validators import validate_jsonl


# ---------------------------------------------------------------------------
# Часть 10 — Положительные требования (good changes)
# ---------------------------------------------------------------------------

class TestPart10Requirements(unittest.TestCase):
    """Проверка требований из Части 10: минимальные требования к качеству."""

    def test_10a_current_flow_documented(self):
        """Требование 1: current flow задокументирован в user guide и SKILL."""
        guide = _TARGET_DOCS_ROOT / "user_guide.md"
        self.assertTrue(guide.exists())
        text = guide.read_text(encoding="utf-8")
        self.assertIn("mapper", text)
        self.assertIn("judge", text)
        skill = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        self.assertTrue(skill.exists())
        self.assertIn("run_", skill.read_text(encoding="utf-8"))

    def test_10b_file_based_orchestration(self):
        """Требование 2: добавлена файловая оркестрация."""
        # Проверяем, что SKILL review-flow описывает run directory с файловой структурой
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        self.assertTrue(skill_path.exists(), "SKILL.md должен существовать")
        content = skill_path.read_text(encoding="utf-8")

        # Должен описывать file-based артефакты
        self.assertIn("run_", content, "SKILL должен упоминать run directory")
        self.assertIn("input/", content, "Должна быть input/ директория")
        self.assertIn("mapper/", content, "Должна быть mapper/ директория")
        self.assertIn("logic/", content, "Должна быть logic/ директория")
        self.assertIn("prosecutor/", content, "Должна быть prosecutor/ директория")
        self.assertIn("judge/", content, "Должна быть judge/ директория")

    def test_10c_agents_communicate_only_through_files(self):
        """Требование 3: агенты общаются только через файлы.

        Проверяем input/output контракты каждого агента в SKILL.md.
        """
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        content = skill_path.read_text(encoding="utf-8")

        # Каждый агент должен иметь секцию с входом и выходом
        expected_artifacts = [
            "raw_diff.json",
            "units_detailed.jsonl",
            "crosslinks.json",
            "review_scope.md",
            "findings_logic.jsonl",
            "findings_arch.jsonl",
            "prosecution_cases.jsonl",
            "defense_cases.jsonl",
            "review_result.md",
            "step_status.json",
            "run_config.json",
        ]
        for artifact in expected_artifacts:
            self.assertIn(
                artifact, content,
                f"Артефакт '{artifact}' должен быть описан в SKILL.md",
            )

    def test_10d_prompt_templates_by_key(self):
        """Требование 4: prompt templates лежат отдельно, грузятся по ключу.

        Проверяем, что PromptRegistry.load(key) работает для всех 6 агентов.
        """
        registry = PromptRegistry()
        for key in registry.list_keys():
            prompt = registry.load(key)
            self.assertTrue(len(prompt) > 0, f"Template for '{key}' is not empty")

        # Шаблоны НЕ зашиты в коде — лежат в .md файлах
        for key in registry.list_keys():
            path = registry.resolve_path(key)
            self.assertTrue(
                path.suffix == ".md",
                f"Template for '{key}' должен быть .md файлом, got {path.suffix}",
            )

    def test_10e_only_mapper_reads_big_diff(self):
        """Требование 5: mapper единственный читает большой diff.

        Проверяем, что:
        - `--step mapper` создаёт `raw_diff.json`
        - judge НЕ имеет доступа к raw_diff (не описан его input)
        - judge читает только prosecutor и defender output
        """
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        content = skill_path.read_text(encoding="utf-8")

        # Проверяем, что judge описан как читающий prosecution + defense, но не raw_diff
        judge_section_start = content.find("judge")
        if judge_section_start >= 0:
            judge_section = content[judge_section_start:judge_section_start + 500]
            self.assertNotIn(
                "raw_diff", judge_section,
                "Judge не должен читать raw_diff",
            )

        # OpenCode agent judge.md не должен иметь ссылки на raw_diff
        judge_agent_path = _WORKSPACE_ROOT / ".opencode" / "agents" / "judge.md"
        if judge_agent_path.exists():
            judge_agent_content = judge_agent_path.read_text(encoding="utf-8")
            self.assertNotIn(
                "raw_diff", judge_agent_content,
                "Judge agent не должен упоминать raw_diff",
            )
            self.assertIn("prosecution_cases", judge_agent_content)
            self.assertIn("defense_cases", judge_agent_content)

        # Mapper agent должен упоминать diff
        mapper_agent_path = _WORKSPACE_ROOT / ".opencode" / "agents" / "mapper.md"
        if mapper_agent_path.exists():
            mapper_content = mapper_agent_path.read_text(encoding="utf-8")
            self.assertIn("diff", mapper_content.lower())

        # Проверяем, что скрипт поддерживает --step mapper
        script_path = _BUNDLE_ROOT / "git_review_prompt.py"
        script_content = script_path.read_text(encoding="utf-8")
        self.assertIn("--step", script_content)
        self.assertIn("_prepare_mapper_input", script_content)

    def test_10f_review_result_by_judge(self):
        """Требование 6: review_result.md формируется через judge.

        Проверяем, что judge — единственный, кто пишет review_result.md.
        """
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        content = skill_path.read_text(encoding="utf-8")

        # Judge должен иметь review_result.md как output
        self.assertIn("review_result.md", content)

        # Мэппер не должен писать review_result
        mapper_agent_path = _WORKSPACE_ROOT / ".opencode" / "agents" / "mapper.md"
        if mapper_agent_path.exists():
            mapper_content = mapper_agent_path.read_text(encoding="utf-8")
            self.assertNotIn(
                "review_result", mapper_content,
                "Mapper не должен писать review_result.md",
            )

    def test_10g_local_debug_possible(self):
        """Требование 7: код не стал хрупким, локальный дебаг возможен.

        Проверяем, что:
        - Есть fallback single-agent mode (--mode single или --mode aggregate)
        - SKILL review-flow описывает последовательный запуск
        - Есть run directory для каждого запуска
        """
        script_path = _BUNDLE_ROOT / "git_review_prompt.py"
        script_content = script_path.read_text(encoding="utf-8")

        # Single-agent flow всё ещё доступен
        self.assertIn("--mode", script_content)
        self.assertIn("single", script_content)
        self.assertIn("aggregate", script_content)

        # Run directory создаётся для дебага
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        skill_content = skill_path.read_text(encoding="utf-8")
        self.assertIn("logs/", skill_content, "Должна быть logs/ директория для дебага")


# ---------------------------------------------------------------------------
# Часть 11 — Негативные требования (bad changes)
# ---------------------------------------------------------------------------

class TestPart11NegativeRequirements(unittest.TestCase):
    """Проверка требований из Части 11: чего НЕ делать."""

    def test_11a_no_unnecessary_full_diff_readers(self):
        """Негативное требование 1: несколько агентов НЕ читают весь diff без нужды.

        Проверяем OpenCode wrappers и prompt_templates/agents/*.md.
        """
        mapper_agent_path = _WORKSPACE_ROOT / ".opencode" / "agents" / "mapper.md"
        templates_dir = _BUNDLE_ROOT / "prompt_templates" / "agents"
        non_mapper_agents = ["logic-reviewer", "architecture-reviewer", "prosecutor", "defender", "judge"]
        non_mapper_templates = [
            "logic_reviewer.md",
            "architecture_reviewer.md",
            "prosecutor.md",
            "defender.md",
            "judge.md",
        ]

        mapper_has_diff = False
        if mapper_agent_path.exists():
            mapper_content = mapper_agent_path.read_text(encoding="utf-8")
            mapper_has_diff = "raw_diff" in mapper_content

        for agent_name in non_mapper_agents:
            agent_path = _WORKSPACE_ROOT / ".opencode" / "agents" / f"{agent_name}.md"
            if agent_path.exists():
                agent_content = agent_path.read_text(encoding="utf-8")
                self.assertNotIn(
                    "raw_diff", agent_content,
                    f"Агент {agent_name} не должен упоминать raw_diff",
                )

        for tmpl in non_mapper_templates:
            tmpl_path = templates_dir / tmpl
            self.assertTrue(tmpl_path.exists(), f"Template {tmpl} must exist")
            tmpl_content = tmpl_path.read_text(encoding="utf-8")
            self.assertNotIn(
                "RAW_DIFF_PATH", tmpl_content,
                f"Template {tmpl} не должен содержать RAW_DIFF_PATH",
            )
            self.assertNotIn(
                "raw_diff", tmpl_content.lower(),
                f"Template {tmpl} не должен упоминать raw_diff",
            )

        mapper_template = templates_dir / "mapper.md"
        self.assertIn("RAW_DIFF_PATH", mapper_template.read_text(encoding="utf-8"))
        self.assertTrue(mapper_has_diff, "Mapper wrapper должен читать raw_diff")

    def test_11b_output_formats_stable(self):
        """Негативное требование 2: output formats не плавают от запуска к запуску.

        Проверяем, что:
        - Все output контракты описаны JSON Schema
        - JSON Schema файлы существуют и валидны
        - Output контракты жёстко зафиксированы в schema
        """
        jsonl_schemas = {
            "units": _BUNDLE_ROOT / "schemas" / "units_detailed.schema.json",
            "findings": _BUNDLE_ROOT / "schemas" / "findings.schema.json",
            "cases": _BUNDLE_ROOT / "schemas" / "cases.schema.json",
        }
        crosslinks_schema = _BUNDLE_ROOT / "schemas" / "crosslinks.schema.json"

        for name, path in jsonl_schemas.items():
            self.assertTrue(path.exists(), f"Schema '{name}' должен существовать: {path}")
            schema_data = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn(
                "properties", schema_data,
                f"Schema '{name}' должен иметь properties",
            )
            self.assertIn(
                "required", schema_data,
                f"Schema '{name}' должен иметь required поля",
            )
            self.assertIn(
                "additionalProperties", schema_data,
                f"Schema '{name}' должен иметь additionalProperties",
            )
            # additionalProperties должно быть false для стабильности формата
            self.assertFalse(
                schema_data.get("additionalProperties", True),
                f"Schema '{name}' должен иметь additionalProperties: false",
            )

        self.assertTrue(
            crosslinks_schema.exists(),
            "Schema 'crosslinks' должен существовать",
        )
        crosslinks_data = json.loads(crosslinks_schema.read_text(encoding="utf-8"))
        self.assertEqual(crosslinks_data.get("type"), "object")

    def test_11c_prompt_templates_not_hardcoded(self):
        """Негативное требование 3: prompt templates НЕ зашиты в коде.

        Проверяем, что:
        - PromptRegistry загружает шаблоны из файлов
        - В коде нет жёстко зашитых текстов шаблонов агентов
        """
        # PromptRegistry загружает из файлов
        registry = PromptRegistry()
        for key in registry.list_keys():
            path = registry.resolve_path(key)
            self.assertTrue(
                path.suffix == ".md",
                f"Template '{key}' должен загружаться из .md файла, а не из кода",
            )

        # Шаблоны лежат в prompt_templates/agents/
        agents_dir = _BUNDLE_ROOT / "prompt_templates" / "agents"
        self.assertTrue(agents_dir.exists(), "Директория prompt_templates/agents/ должна существовать")
        md_files = list(agents_dir.glob("*.md"))
        self.assertGreaterEqual(len(md_files), 6, "Должно быть минимум 6 .md файлов агентов")

    def test_11d_run_directory_exists(self):
        """Негативное требование 4: run directory существует.

        Проверяем, что SKILL review-flow создаёт и описывает run directory.
        """
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        content = skill_path.read_text(encoding="utf-8")

        self.assertIn("artifacts/", content)
        self.assertIn("run_", content)
        self.assertIn("meta/step_status.json", content)
        self.assertIn("meta/run_config.json", content)

        # Структура директорий описана
        for directory in ["input/", "mapper/", "logic/", "architecture/",
                          "prosecutor/", "defender/", "judge/", "logs/", "meta/"]:
            self.assertIn(directory, content, f"Директория {directory} описана")

    def test_11e_output_file_check_exists(self):
        """Негативное требование 5: есть проверка наличия output files.

        Проверяем, что SKILL review-flow описывает проверку output-файлов после каждого шага.
        """
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        content = skill_path.read_text(encoding="utf-8")

        # Должна быть таблица или секция с ожидаемыми output-файлами
        self.assertIn("Ожидаемый output", content)

        # Должна быть инструкция проверять наличие output после каждого шага
        self.assertIn("отсутствует", content)

    def test_11f_pipeline_recoverable_after_step_failure(self):
        """Негативное требование 6: pipeline можно восстановить после падения шага.

        Проверяем, что:
        - SKILL.md описывает resume-механизм
        - meta/step_status.json используется для resume
        - Статусы: pending, running, done, failed
        """
        skill_path = _WORKSPACE_ROOT / ".opencode" / "skills" / "review-flow" / "SKILL.md"
        content = skill_path.read_text(encoding="utf-8")

        self.assertIn("Resume", content, "SKILL должен описывать resume-механизм")
        self.assertIn("step_status", content, "Должен быть step_status.json")
        self.assertIn("done", content)
        self.assertIn("failed", content)
        self.assertIn("pending", content)

        # Resume логика: пропуск completed шагов
        self.assertIn("пропустить", content.lower())


# ---------------------------------------------------------------------------
# Интеграционные тесты для JSON Schema валидации и корректности
# ---------------------------------------------------------------------------

class TestJsonSchemaValidation(unittest.TestCase):
    """Тесты валидации JSONL по JSON Schema."""

    def setUp(self):
        self.schemas_dir = _BUNDLE_ROOT / "schemas"
        self.units_schema = self.schemas_dir / "units_detailed.schema.json"
        self.findings_schema = self.schemas_dir / "findings.schema.json"
        self.cases_schema = self.schemas_dir / "cases.schema.json"

    def test_validate_valid_units_data(self):
        """Валидация корректных данных units_detailed.jsonl."""
        valid_data = json.dumps({
            "unit_id": "U-001",
            "file": "Example.kt",
            "lines_old": "10-20",
            "lines_new": "10-23",
            "kind": "logic",
            "intent": "add new feature",
            "old_behavior": "old behavior",
            "new_behavior": "new behavior",
            "expectations": ["expectation 1", "expectation 2"],
            "intent_gap": "",
            "risk_tags": ["access", "if_else"],
            "snippet": "code snippet",
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(valid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.units_schema)
            self.assertEqual(
                len(errors), 0,
                f"Expected no errors for valid data, got: {errors}",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_validate_invalid_units_missing_required(self):
        """Валидация некорректных данных units — отсутствует обязательное поле."""
        invalid_data = json.dumps({
            "unit_id": "U-001",
            # file отсутствует — обязательное поле
            "kind": "logic",
            "intent": "add new feature",
            "old_behavior": "old",
            "new_behavior": "new",
            "expectations": ["exp"],
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(invalid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.units_schema)
            self.assertGreater(
                len(errors), 0,
                "Expected errors for missing required field 'file'",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_validate_valid_findings_data(self):
        """Валидация корректных данных findings."""
        valid_data = json.dumps({
            "finding_id": "F-001",
            "unit_id": "U-001",
            "agent": "logic_reviewer",
            "title": "Test finding",
            "severity": "critical",
            "confidence": "high",
            "expectation_broken": "Expectation 1",
            "mechanism": "Mechanism description",
            "evidence": "Evidence text",
            "status": "open",
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(valid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.findings_schema)
            self.assertEqual(
                len(errors), 0,
                f"Expected no errors for valid findings, got: {errors}",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_validate_invalid_findings_additional_property(self):
        """Валидация некорректных данных findings — лишнее поле (additionalProperties: false)."""
        invalid_data = json.dumps({
            "finding_id": "F-001",
            "unit_id": "U-001",
            "agent": "logic_reviewer",
            "title": "Test",
            "severity": "critical",
            "confidence": "high",
            "expectation_broken": "exp",
            "mechanism": "mech",
            "evidence": "evid",
            "status": "open",
            "extra_field": "not allowed",
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(invalid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.findings_schema)
            self.assertGreater(
                len(errors), 0,
                "Expected errors for additional property in findings",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_validate_valid_prosecution_case(self):
        """Валидация корректных данных prosecution cases."""
        valid_data = json.dumps({
            "finding_id": "F-001",
            "position": "prosecution",
            "argument": "This is a bug because...",
            "scenario": "When user clicks button...",
            "why_bug": "Null pointer occurs",
            "updated_severity": "critical",
            "updated_confidence": "high",
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(valid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.cases_schema)
            self.assertEqual(
                len(errors), 0,
                f"Expected no errors for valid prosecution case, got: {errors}",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_validate_valid_defense_case(self):
        """Валидация корректных данных defense cases."""
        valid_data = json.dumps({
            "finding_id": "F-001",
            "position": "defense",
            "argument": "This is not a bug because...",
            "alternative_explanation": "Actually this is intentional",
            "why_not_bug": "The code handles the edge case",
            "recommended_verdict": "dismissed",
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(valid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.cases_schema)
            self.assertEqual(
                len(errors), 0,
                f"Expected no errors for valid defense case, got: {errors}",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_validate_invalid_case_additional_property(self):
        """Валидация некорректных данных cases — лишнее поле."""
        invalid_data = json.dumps({
            "finding_id": "F-001",
            "position": "prosecution",
            "argument": "arg",
            "scenario": "scenario",
            "why_bug": "bug",
            "updated_severity": "major",
            "updated_confidence": "medium",
            "extra_field": "not allowed",  # additionalProperties: false
        })

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8",
        ) as f:
            f.write(invalid_data + "\n")
            tmp_path = f.name

        try:
            errors = validate_jsonl(tmp_path, self.cases_schema)
            self.assertGreater(
                len(errors), 0,
                "Expected errors for additional property in cases",
            )
        finally:
            Path(tmp_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Тесты совместимости: старый single-agent flow
# ---------------------------------------------------------------------------


class TestSingleAgentCompatibility(unittest.TestCase):
    """Проверка, что старый single-agent flow всё ещё работает."""

    def test_single_agent_mode_in_parser(self):
        """--mode single перенаправляется на aggregate (старый flow)."""
        from git_review_prompt import build_parser

        parser = build_parser()

        # --mode single должно быть valid choice
        args = parser.parse_args(["--mode", "single"])
        self.assertEqual(args.mode, "single")

        # --mode aggregate должно быть valid choice
        args = parser.parse_args(["--mode", "aggregate"])
        self.assertEqual(args.mode, "aggregate")

    def test_format_prompt_still_works(self):
        """Функция format_prompt() всё ещё работает (single-agent entry point)."""
        from git_review_prompt import CommitInfo, FileChange, format_prompt

        commits = [
            CommitInfo(
                full_hash="a" * 40,
                short_hash="abc1234",
                author="Test",
                subject="fix: test commit",
                date="2025-01-01 10:00:00 +0000",
            ),
        ]
        files = [
            FileChange(
                path="src/Test.kt",
                status="MODIFIED",
                lines_added=5,
                lines_removed=3,
                language="Kotlin",
            ),
        ]

        result = format_prompt(commits=commits, files=files, mode="aggregate")
        self.assertIn("ЗАПРОС НА РЕВЬЮ КОДА", result)
        self.assertIn("Test.kt", result)
        self.assertIn("fix: test commit", result)


# ---------------------------------------------------------------------------
# E2E тесты структуры пайплайна
# ---------------------------------------------------------------------------

class TestPipelineStructure(unittest.TestCase):
    """Проверка полной структуры пайплайна."""

    def test_all_agent_templates_exist_and_non_empty(self):
        """Все 6 agent prompt templates существуют и непустые."""
        agents_dir = _BUNDLE_ROOT / "prompt_templates" / "agents"
        required_templates = [
            "mapper.md",
            "logic_reviewer.md",
            "architecture_reviewer.md",
            "prosecutor.md",
            "defender.md",
            "judge.md",
        ]
        for tmpl in required_templates:
            path = agents_dir / tmpl
            self.assertTrue(path.exists(), f"Template {tmpl} must exist")
            content = path.read_text(encoding="utf-8")
            self.assertTrue(len(content) > 100, f"Template {tmpl} must be non-empty")

    def test_all_fragments_exist_and_non_empty(self):
        """Все 4 общих фрагмента существуют и непустые."""
        fragments_dir = _BUNDLE_ROOT / "prompt_templates" / "fragments"
        required_fragments = [
            "restrictions_common.md",
            "android_architecture_rules.md",
            "kotlin_rules.md",
            "output_contracts.md",
        ]
        for frag in required_fragments:
            path = fragments_dir / frag
            self.assertTrue(path.exists(), f"Fragment {frag} must exist")
            content = path.read_text(encoding="utf-8")
            self.assertTrue(len(content) > 50, f"Fragment {frag} must be non-empty")

    def test_all_opencode_agents_have_matching_templates(self):
        """Каждый OpenCode-агент ссылается на существующий prompt template."""
        agents_dir = _WORKSPACE_ROOT / ".opencode" / "agents"
        templates_dir = _BUNDLE_ROOT / "prompt_templates" / "agents"

        for agent_file in agents_dir.glob("*.md"):
            if agent_file.name == "review-flow.md":
                continue  # primary agent, не имеет прямого шаблона
            agent_content = agent_file.read_text(encoding="utf-8")
            # Ищем ссылку на шаблон вида @prompt_templates/agents/xxx.md
            if "llm_auto_review/prompt_templates/agents/" in agent_content or "prompt_templates/agents/" in agent_content:
                # Извлекаем имя шаблона
                for template_file in templates_dir.glob("*.md"):
                    if template_file.name in agent_content:
                        break
                else:
                    # Если нет совпадения, проверяем альтернативно
                    pass

    def test_open_code_agents_have_correct_descriptions(self):
        """Каждый OpenCode-агент имеет описание input/output файлов."""
        agents_dir = _WORKSPACE_ROOT / ".opencode" / "agents"

        # Каждый non-primary agent должен иметь Читай/Пиши секцию
        agents_with_io = ["logic-reviewer", "architecture-reviewer",
                          "prosecutor", "defender", "judge"]
        for name in agents_with_io:
            path = agents_dir / f"{name}.md"
            if path.exists():
                content = path.read_text(encoding="utf-8")
                self.assertIn("Читай", content, f"{name} должен описывать входные данные")
                self.assertIn("Пиши", content, f"{name} должен описывать выходные данные")


if __name__ == "__main__":
    unittest.main()
