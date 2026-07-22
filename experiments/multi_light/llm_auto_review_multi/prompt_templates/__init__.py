"""Prompt templates loader for git_review_prompt.

Загружает шаблоны промптов из .md файлов.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from llm_git_utils.config.platform_rules import (
    PlatformResolution,
    resolve_fragment_path,
    set_runtime_platform_resolution,
)

# Директория с шаблонами (относительно этого файла)
TEMPLATES_DIR = Path(__file__).parent
DEFAULT_PRESET_STEM = "base"
DEFAULT_REVIEW_PRESET = "expect"
BASE_PRESET_FILE = TEMPLATES_DIR / f"{DEFAULT_PRESET_STEM}.md"

# CLI/IDE алиасы → stem .md (ключи уже в normalize_preset_token: lower, `-` → `_`)
PRESET_ALIASES: Dict[str, str] = {
    "prompt": "base",
    "adversary": "adversarial",
    "inner_debate": "adversarial",
}

# Снятые имена (только для подсказок в CLI); не резолвятся в пресет
REMOVED_PRESET_ALIASES: Dict[str, str] = {
    "arch1_1": "semantic",
    "arch1_2": "adversarial",
    "expectation": "semantic",
    "expectations": "semantic",
    "semantic_expectations": "semantic",
}

# Порядок в меню и документации
PRESET_DISPLAY_ORDER: List[str] = [
    "expect",
    "base",
    "deep",
    "debate",
    "extreme",
    "semantic",
    "adversarial",
]

# Кэш загруженных промптов
_prompts_cache: Dict[str, str] = {}
# Ключи из DEFAULT_PROMPTS, отсутствующие в последнем загруженном файле (до подмешивания дефолтов)
_missing_keys_after_load: List[str] = []
# Имя активного пресета (stem .md файла)
_active_preset: str = DEFAULT_PRESET_STEM

DEFAULT_PROMPTS: Dict[str, str] = {
    "01_KEY_REVIEWER_ROLE": "## Роль\nТы опытный ревьюер кода и фокусируешься на реальных рисках.",
    "02_HOWTO_BODY": "Проведи ревью diff и выдели только важные замечания по качеству и рискам.",
    "03_CONTEXT_DESCRIPTION": "Ниже приложен дополнительный кодовый контекст для анализа.",
    "04_KEY_RESTRICTIONS": "Не выдумывай детали. Если данных недостаточно, явно укажи это.",
    "05_KEY_WHAT_TO_LOOK": "Проверь баги, регрессии, безопасность, производительность и покрытие тестами.",
    "06_REVIEW_STRUCTURE": "Сначала критичные проблемы, затем вопросы/допущения, потом краткий итог.",
    "07_OUTPUT_FORMAT": "Форматируй ответ списком с ссылками на файлы и конкретные участки кода.",
}


def _active_path() -> Path:
    return TEMPLATES_DIR / f"{_active_preset}.md"


def _build_default_prompt_md() -> str:
    parts = []
    for key, text in DEFAULT_PROMPTS.items():
        parts.append(f"!!! {key}\n{text}\n")
    return "\n".join(parts).strip() + "\n"


def normalize_preset_token(name: str) -> str:
    """Нормализация имени пресета из CLI/IDE: регистр, дефисы."""
    return name.strip().lower().replace("-", "_")


def resolve_preset(name: str) -> str:
    """Каноническое имя пресета (алиасы ``prompt`` → ``base``, …).

    ``expect`` и ``semantic`` — **разные** файлы; префиксное совпадение не применяется.
    Имена ``expectation*`` / ``expectations`` сняты — см. ``REMOVED_PRESET_ALIASES``.
    """
    token = normalize_preset_token(name)
    return PRESET_ALIASES.get(token, token)


def removed_preset_replacement(name: str) -> Optional[str]:
    """Если имя снято (``expectations``), вернуть канонический пресет для подсказки; иначе ``None``."""
    return REMOVED_PRESET_ALIASES.get(normalize_preset_token(name))


def format_preset_resolution(requested: str) -> str:
    """Строка для лога: «semantic (запрошен: expectations)»."""
    canonical = resolve_preset(requested)
    if normalize_preset_token(requested) == canonical:
        return canonical
    return f"{canonical} (запрошен: {requested})"


def _ensure_base_preset_file_exists() -> None:
    """Создаёт файл-заглушку, если base.md отсутствует или пустой."""
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    if not BASE_PRESET_FILE.exists():
        BASE_PRESET_FILE.write_text(_build_default_prompt_md(), encoding="utf-8")
        return

    if not BASE_PRESET_FILE.read_text(encoding="utf-8").strip():
        BASE_PRESET_FILE.write_text(_build_default_prompt_md(), encoding="utf-8")


def list_presets() -> List[str]:
    """Имена доступных пресетов (stem .md): base первым, затем deep/expect/debate, прочие по алфавиту."""
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    stems: List[str] = []
    for path in TEMPLATES_DIR.glob("*.md"):
        if path.name.startswith("."):
            continue
        stems.append(path.stem)
    if not stems:
        return []
    ordered = [p for p in PRESET_DISPLAY_ORDER if p in stems]
    extra = sorted(s for s in stems if s not in PRESET_DISPLAY_ORDER)
    return ordered + extra


def set_preset(name: str) -> None:
    """Переключить активный пресет и сбросить кэш.

    Принимает каноническое имя или алиас (``-p prompt`` → ``base``, …).

    Для ``base`` файл может отсутствовать — он будет создан при первой загрузке.

    Raises:
        FileNotFoundError: если файл ``{canonical}.md`` не существует (кроме пресета ``base``).
    """
    global _prompts_cache, _active_preset, _missing_keys_after_load
    canonical = resolve_preset(name)  # нормализует регистр и алиасы
    path = TEMPLATES_DIR / f"{canonical}.md"
    if canonical != DEFAULT_PRESET_STEM and not path.exists():
        raise FileNotFoundError(str(path))
    _active_preset = canonical
    _prompts_cache = {}
    _missing_keys_after_load = []


def set_platform_resolution(resolution: Optional[PlatformResolution]) -> None:
    """Set platform context for virtual fragments and reset rendered prompt cache."""
    global _prompts_cache, _missing_keys_after_load
    set_runtime_platform_resolution(resolution)
    _prompts_cache = {}
    _missing_keys_after_load = []


def get_missing_keys() -> List[str]:
    """Ключи из DEFAULT_PROMPTS, которых не было в последнем загруженном шаблоне (пустые значения считаются отсутствующими)."""
    load_prompts()
    return list(_missing_keys_after_load)


def load_prompts() -> Dict[str, str]:
    """Загрузить все промпты из активного .md файла.

    Returns:
        Словарь {ключ: текст}
    """
    global _prompts_cache, _missing_keys_after_load

    if _prompts_cache:
        return _prompts_cache

    if _active_preset == DEFAULT_PRESET_STEM:
        _ensure_base_preset_file_exists()
        content = BASE_PRESET_FILE.read_text(encoding="utf-8")
    else:
        active = _active_path()
        if not active.exists():
            raise FileNotFoundError(str(active))
        content = active.read_text(encoding="utf-8")

    # Single-mode presets and agent prompts can include platform-aware bundle/project fragments.
    reg = PromptRegistry(search_from=Path.cwd())
    for _ in range(5):
        expanded = expand_fragments(content, reg)
        if expanded == content:
            break
        content = expanded

    parsed = _parse_prompts(content)
    _missing_keys_after_load = [
        key for key in DEFAULT_PROMPTS if not (parsed.get(key) and str(parsed.get(key)).strip())
    ]

    _prompts_cache = dict(parsed)
    for key, fallback in DEFAULT_PROMPTS.items():
        if not _prompts_cache.get(key):
            _prompts_cache[key] = fallback
    return _prompts_cache


def get_active_preset() -> str:
    """Имя активного пресета (stem .md), установленного через ``set_preset``."""
    return _active_preset


def get_prompt(key: str) -> str:
    """Получить промпт по ключу.

    Args:
        key: Ключ промпта (например, 'HOWTO_BODY', 'FOCUS_FULL')

    Returns:
        Текст промпта
    """
    prompts = load_prompts()
    return prompts.get(key, "")


def _parse_prompts(content: str) -> Dict[str, str]:
    """Парсить содержимое prompt.md файла.

    Формат:
        ## KEY_NAME
        Текст промпта...

        ## ANOTHER_KEY
        Другой текст...

    Args:
        content: Содержимое файла

    Returns:
        Словарь {ключ: текст}
    """
    result: Dict[str, str] = {}

    # Разделяем по специальным маркерам !!! KEY (не markdown, избегаем конфликтов)
    # Паттерн: маркер !!! KEY_NAME, потом контент до следующего !!! или конца
    pattern = r"!!!\s+(\w+)\s*\n(.*?)(?=\n!!!\s+|\Z)"

    for match in re.finditer(pattern, content, re.DOTALL):
        key = match.group(1).strip()
        value = match.group(2).strip()
        if key:  # Only add non-empty keys
            result[key] = value

    return result


# ---------------------------------------------------------------------------
# PromptRegistry — загрузка шаблонов агентов по ключу (multi-agent)
# ---------------------------------------------------------------------------


class PromptRegistry:
    """Реестр шаблонов промптов для multi-agent архитектуры.

    Загружает шаблоны агентов из ``prompt_templates/agents/`` и общие
    фрагменты из ``prompt_templates/fragments/``.

    Пример::

        registry = PromptRegistry()
        prompt = registry.load("mapper")
        fragment = registry.load_fragment("restrictions_common.md")
        rendered = render_template(prompt, {"RAW_DIFF_PATH": "/tmp/run/input/raw_diff.md"})
    """

    def __init__(
        self,
        base_dir: Optional[str | Path] = None,
        *,
        search_from: Optional[str | Path] = None,
    ) -> None:
        """Инициализировать реестр.

        Args:
            base_dir: Путь к корню с шаблонами (по умолчанию
                      ``prompt_templates/``, т.е. директория этого файла).
            search_from: Каталог для поиска ``.llm-review/`` (обычно run_dir или cwd).
        """
        self.base_dir = Path(base_dir) if base_dir is not None else TEMPLATES_DIR
        self.search_from = Path(search_from) if search_from is not None else None
        self._fragments_dir = self.base_dir / "fragments"

        # Маппинг ключ агента → относительный путь от base_dir
        self._mapping: Dict[str, str] = {
            "mapper": "agents/mapper.md",
            "logic_reviewer": "agents/logic_reviewer.md",
            "architecture_reviewer": "agents/architecture_reviewer.md",
            "prosecutor": "agents/prosecutor.md",
            "defender": "agents/defender.md",
            "judge": "agents/judge.md",
            "consolidated_reviewer": "agents/consolidated_reviewer.md",
        }

    def load(self, key: str) -> str:
        """Загрузить шаблон агента по ключу.

        Args:
            key: Ключ агента (``mapper``, ``logic_reviewer``, …).

        Returns:
            Содержимое шаблона.

        Raises:
            KeyError: Если ключ не найден в маппинге.
            FileNotFoundError: Если файл шаблона не существует.
        """
        if key not in self._mapping:
            known = ", ".join(sorted(self._mapping))
            raise KeyError(f"Unknown prompt key {key!r}. Known keys: {known}")

        path = self.base_dir / self._mapping[key]
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}")
        return path.read_text(encoding="utf-8")

    def load_fragment(self, name: str) -> str:
        """Загрузить фрагмент: overlay ``.llm-review/fragments/`` → bundle.

        ``platform_rules.md`` и ``bug_patterns.md`` — через ``platform_rules.resolve_*`` (``platform`` id / overlay).
        """
        path = resolve_fragment_path(
            self._fragments_dir,
            name,
            search_from=self.search_from,
        )
        return path.read_text(encoding="utf-8")

    def list_keys(self) -> List[str]:
        """Список всех известных ключей агентов."""
        return list(self._mapping.keys())

    def resolve_path(self, key: str) -> Path:
        """Вернуть полный путь к файлу шаблона (без проверки существования)."""
        return self.base_dir / self._mapping[key]


_FRAGMENT_PATTERN = re.compile(r"\{\{FRAGMENT:([^}]+)\}\}")


def render_template(text: str, variables: Dict[str, str]) -> str:
    """Простая подстановка переменных в шаблон.

    Заменяет все вхождения ``{{KEY}}`` на соответствующее значение из
    ``variables``. Если переменная не найдена — ``{{KEY}}`` остаётся как есть.

    Args:
        text: Исходный текст шаблона.
        variables: Словарь {имя_переменной: значение}.

    Returns:
        Текст с подставленными значениями.
    """
    result = text
    for key, value in variables.items():
        result = result.replace("{{" + key + "}}", value)
    return result


def normalize_run_dir(path: Path) -> Path:
    """Нормализовать путь к корню run directory.

    ``--run-dir`` / ``-o`` для ``--step mapper`` означает run directory (например
    ``artifacts/review_20250101_120000/``). Если передан ``.../input`` или
    ``.../input/``, используется родительская директория, чтобы не создавать
    вложенный ``input/input/``.
    """
    from llm_git_utils.run.state import canonical_artifacts_run_path

    resolved = canonical_artifacts_run_path(path).resolve()
    if resolved.name == "input":
        return resolved.parent
    return resolved


def resolve_review_output_paths(
    *,
    output: Optional[str] = None,
    run_dir: Optional[str] = None,
    input_dir: Optional[str] = None,
) -> tuple[Path, Path]:
    """Вернуть ``(run_directory, input_directory)`` для setup/mapper/multi.

    Приоритет run directory: ``--run-dir`` → ``--input-dir`` (родитель) → ``-o`` (нормализованный).
    ``--input-dir`` задаёт каталог записи артефактов (``raw_diff.json`` и т.д.) напрямую.
    """
    if run_dir is not None:
        root = normalize_run_dir(Path(run_dir))
    elif input_dir is not None:
        root = normalize_run_dir(Path(input_dir))
    elif output is not None:
        root = normalize_run_dir(Path(output))
    else:
        raise ValueError("Укажите --run-dir, --input-dir или -o как run directory.")

    if input_dir is not None:
        inp = Path(input_dir).resolve()
        return root, inp
    return root, root / "input"


def build_run_path_variables(run_dir: Path) -> Dict[str, str]:
    """Канонические абсолютные пути артефактов внутри run directory."""
    root = normalize_run_dir(run_dir)
    input_dir = root / "input"
    mapper_dir = root / "mapper"
    logic_dir = root / "logic"
    arch_dir = root / "architecture"
    prosecutor_dir = root / "prosecutor"
    defender_dir = root / "defender"
    judge_dir = root / "judge"

    prosecution_path = str((prosecutor_dir / "prosecution_cases.jsonl").resolve())
    defense_path = str((defender_dir / "defense_cases.jsonl").resolve())
    consolidated_dir = root / "consolidated"
    findings_output = str((consolidated_dir / "findings.jsonl").resolve())
    context_deps = str((input_dir / "context_dependencies.md").resolve())
    adversarial_scope = str((root / "meta" / "adversarial_scope.json").resolve())

    from llm_git_utils.run.selective_adversarial import scope_ids_for_prompt

    scope_ids = scope_ids_for_prompt(root)

    return {
        "RUN_DIR": str(root.resolve()),
        "RAW_DIFF_PATH": str((input_dir / "raw_diff.json").resolve()),
        "SURROUNDING_CONTEXT_PATH": str((input_dir / "surrounding_context.md").resolve()),
        "UNITS_PATH": str((mapper_dir / "units_detailed.jsonl").resolve()),
        "CROSSLINKS_PATH": str((mapper_dir / "crosslinks.json").resolve()),
        "REVIEW_SCOPE_PATH": str((mapper_dir / "review_scope.md").resolve()),
        "FINDINGS_LOGIC_PATH": str((logic_dir / "findings_logic.jsonl").resolve()),
        "FINDINGS_ARCH_PATH": str((arch_dir / "findings_arch.jsonl").resolve()),
        "PROSECUTION_OUTPUT_PATH": prosecution_path,
        "PROSECUTION_PATH": prosecution_path,
        "DEFENSE_OUTPUT_PATH": defense_path,
        "DEFENSE_PATH": defense_path,
        "REVIEW_RESULT_PATH": str((judge_dir / "review_result.md").resolve()),
        "FINDINGS_OUTPUT_PATH": findings_output,
        "CONTEXT_DEPENDENCIES_PATH": context_deps,
        "ADVERSARIAL_SCOPE_PATH": adversarial_scope,
        "FINDINGS_IN_SCOPE_IDS": scope_ids,
    }


def expand_fragments(
    text: str,
    registry: PromptRegistry,
    *,
    known_fp_body: str = "",
) -> str:
    """Подставить ``{{FRAGMENT:name.md}}`` содержимым из ``fragments/``."""
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1).strip()
        if name == "known_false_positives.md" and not known_fp_body.strip():
            return ""
        content = registry.load_fragment(name)
        if name == "known_false_positives.md":
            content = render_template(content, {"KNOWN_FP_BODY": known_fp_body})
        return content

    result = text
    for _ in range(5):
        expanded = _FRAGMENT_PATTERN.sub(_replace, result)
        if expanded == result:
            break
        result = expanded
    return result


def render_agent_prompt(
    key: str,
    run_dir: Path,
    extra_variables: Optional[Dict[str, str]] = None,
    registry: Optional[PromptRegistry] = None,
    *,
    inject_feedback: bool = True,
) -> str:
    """Полностью отрендерить prompt агента для run directory.

    Порядок: загрузка шаблона → fragments → path variables → extra variables.
    """
    reg = registry or PromptRegistry(search_from=run_dir)
    if key in ("prosecutor", "defender"):
        from llm_git_utils.run.selective_adversarial import ensure_adversarial_scope

        ensure_adversarial_scope(run_dir)
    template = reg.load(key)
    known_fp_body = ""
    if inject_feedback:
        from llm_git_utils.config.feedback import build_known_fp_body

        try:
            known_fp_body = build_known_fp_body(run_dir.resolve(), run_dir=run_dir)
        except ValueError:
            raise
    text = expand_fragments(template, reg, known_fp_body=known_fp_body)
    variables = build_run_path_variables(run_dir)
    if extra_variables:
        variables = {**variables, **extra_variables}
    return render_template(text, variables)
