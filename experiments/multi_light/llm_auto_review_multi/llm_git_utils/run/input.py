"""Канонический контракт review-входа для multi-agent пайплайна.

Артефакты пишутся в ``<run_dir>/input/`` и читаются только mapper (и setup).
Пишет стабильные ``input/``-артефакты для mapper и single setup.
"""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
from typing import List, Literal, Optional, Sequence

from llm_git_utils.git.diff_format import (
    CommitInfo,
    ContextFile,
    FileChange,
    build_structured_diff,
    format_file_change,
    get_format_labels,
    structured_diff_to_json,
    structured_diff_to_xml,
)

DiffFormat = Literal["markdown", "json", "xml"]
DEFAULT_DIFF_FORMAT: DiffFormat = "json"

RAW_DIFF_JSON_FILENAME = "raw_diff.json"
RAW_DIFF_MD_FILENAME = "raw_diff.md"
RAW_DIFF_XML_FILENAME = "raw_diff.xml"
# Back-compat alias: primary mapper artifact is JSON.
RAW_DIFF_FILENAME = RAW_DIFF_JSON_FILENAME
SURROUNDING_CONTEXT_FILENAME = "surrounding_context.md"
CONTEXT_DEPENDENCIES_FILENAME = "context_dependencies.md"
ACCESS_POLARITY_HINTS_FILENAME = "access_polarity_hints.md"
PR_DESCRIPTION_FILENAME = "pr_description.md"
REVIEW_INPUT_META_FILENAME = "review_input_meta.json"

INPUT_DIR_NAME = "input"

# Сегменты путей, которые не должны попадать в surrounding_context (шум / тесты / моки).
CONTEXT_SKIP_PATH_SEGMENTS = (
    "/test/",
    "/tests/",
    "/__tests__/",
    "/mock/",
    "/mocks/",
    "/__mocks__/",
    "/generated/",
    "/.generated/",
    "/fixtures/",
)

# Glob-паттерны для исключения контекстных файлов (согласованы с DEFAULT_EXCLUDES в git_review_prompt).
CONTEXT_SKIP_GLOBS: tuple[str, ...] = (
    "*.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "*.generated.*",
    "*.g.dart",
    "*.freezed.dart",
    "*.min.js",
    "*.min.css",
    "*.map",
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "credentials.json",
    "secrets.*",
    "*.secret",
    "id_rsa",
    "id_ed25519",
    "*.tfstate",
    "*.tfstate.backup",
    "*.sqlite",
    "*.db",
    "*.backup",
    "*.bak",
    "*.dump",
)

LINE_MARKERS = ("ДОБАВЛЕНО", "УДАЛЕНО", "КОНТЕКСТ")


def is_excluded_context_path(path: str, extra_patterns: Optional[Sequence[str]] = None) -> bool:
    """Проверить, нужно ли исключить путь из surrounding_context (sensitive / generated / test)."""
    normalized = path.replace("\\", "/")
    lower = normalized.lower()
    for segment in CONTEXT_SKIP_PATH_SEGMENTS:
        if segment in lower:
            return True
    basename = Path(normalized).name
    patterns = list(CONTEXT_SKIP_GLOBS)
    if extra_patterns:
        patterns.extend(extra_patterns)
    for pattern in patterns:
        if fnmatch.fnmatch(basename, pattern) or fnmatch.fnmatch(normalized, pattern):
            return True
        if "/" in pattern and fnmatch.fnmatch(normalized, f"*/{pattern}"):
            return True
    return False


def build_raw_diff_content(
    commits: List[CommitInfo],
    files: List[FileChange],
    *,
    lang: str = "ru",
) -> str:
    """Сформировать содержимое ``input/raw_diff.md`` (formatted diff для mapper)."""
    labels = get_format_labels(lang)
    lines: List[str] = [
        "# Сырой diff для mapper",
        "",
        f"Всего файлов: {len(files)}",
        f"Всего коммитов: {len(commits)}",
        "",
        "---",
        "",
    ]
    for file_change in files:
        lines.append(format_file_change(file_change, labels))
    return "\n".join(lines).rstrip() + "\n"


def build_surrounding_context_content(context_files: List[ContextFile]) -> str:
    """Сформировать содержимое ``input/surrounding_context.md``."""
    lines: List[str] = [
        "# Контекст: используемые модели и классы",
        "",
    ]
    for context_file in context_files:
        refs = ", ".join(f"`{name}`" for name in context_file.referenced_names)
        lang_note = f", язык: {context_file.language}" if context_file.language else ""
        lines.extend([
            f"## Файл: `{context_file.path}` ({refs}{lang_note})",
            "",
            "```",
            context_file.content.rstrip(),
            "```",
            "",
        ])
    return "\n".join(lines).rstrip() + "\n"


def build_review_input_meta(
    commits: List[CommitInfo],
    files: List[FileChange],
) -> dict:
    """Метаданные review-входа (статусы файлов, счётчики) для mapper / orchestrator."""
    return {
        "schema_version": 1,
        "commits_count": len(commits),
        "files_count": len(files),
        "commits": [
            {
                "short_hash": c.short_hash,
                "full_hash": c.full_hash,
                "author": c.author,
                "subject": c.subject,
                "date": c.date,
            }
            for c in commits
        ],
        "files": [
            {
                "path": fc.path,
                "old_path": fc.old_path,
                "status": fc.status,
                "language": fc.language,
                "lines_added": fc.lines_added,
                "lines_removed": fc.lines_removed,
            }
            for fc in files
        ],
    }


def write_review_input(
    run_dir: Path,
    commits: List[CommitInfo],
    files: List[FileChange],
    context_files: Optional[List[ContextFile]] = None,
    *,
    context_dependencies_md: Optional[str] = None,
    access_polarity_hints_md: Optional[str] = None,
    write_meta: bool = True,
    diff_format: DiffFormat = DEFAULT_DIFF_FORMAT,
    input_dir: Optional[Path] = None,
) -> dict[str, Path]:
    """Записать канонические артефакты review-входа.

    По умолчанию пишет в ``run_dir/input/``. Если передан ``input_dir``, файлы
    создаются в этом каталоге без дополнительного вложения ``input/``.

    ``diff_format``:
      - ``json`` (default): ``raw_diff.json`` only
      - ``markdown``: ``raw_diff.json`` + ``raw_diff.md`` (dual-write)
      - ``xml``: ``raw_diff.json`` + ``raw_diff.xml``

    Returns:
        Словарь имён артефактов → абсолютные пути созданных файлов.
    """
    target_input = input_dir.resolve() if input_dir is not None else run_dir / INPUT_DIR_NAME
    target_input.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    structured = build_structured_diff(commits, files)
    json_path = target_input / RAW_DIFF_JSON_FILENAME
    json_path.write_text(structured_diff_to_json(structured), encoding="utf-8")
    written["raw_diff"] = json_path.resolve()
    written["raw_diff_json"] = json_path.resolve()

    if diff_format == "markdown":
        md_path = target_input / RAW_DIFF_MD_FILENAME
        md_path.write_text(build_raw_diff_content(commits, files), encoding="utf-8")
        written["raw_diff_md"] = md_path.resolve()
    elif diff_format == "xml":
        xml_path = target_input / RAW_DIFF_XML_FILENAME
        xml_path.write_text(structured_diff_to_xml(structured), encoding="utf-8")
        written["raw_diff_xml"] = xml_path.resolve()

    if context_files:
        ctx_path = target_input / SURROUNDING_CONTEXT_FILENAME
        ctx_path.write_text(build_surrounding_context_content(context_files), encoding="utf-8")
        written["surrounding_context"] = ctx_path.resolve()

    if context_dependencies_md is not None:
        deps_path = target_input / CONTEXT_DEPENDENCIES_FILENAME
        deps_path.write_text(context_dependencies_md, encoding="utf-8")
        written["context_dependencies"] = deps_path.resolve()

    if access_polarity_hints_md:
        hints_path = target_input / ACCESS_POLARITY_HINTS_FILENAME
        hints_path.write_text(access_polarity_hints_md, encoding="utf-8")
        written["access_polarity_hints"] = hints_path.resolve()

    if write_meta:
        meta_path = target_input / REVIEW_INPUT_META_FILENAME
        meta_path.write_text(
            json.dumps(build_review_input_meta(commits, files), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        written["meta"] = meta_path.resolve()

    pr_path = ensure_pr_description_stub(run_dir)
    written["pr_description"] = pr_path

    return written


def ensure_pr_description_stub(run_dir: Path) -> Path:
    """Создать пустой ``input/pr_description.md``, если файла ещё нет (optional input)."""
    input_dir = run_dir / INPUT_DIR_NAME
    input_dir.mkdir(parents=True, exist_ok=True)
    path = input_dir / PR_DESCRIPTION_FILENAME
    if not path.exists():
        path.write_text(
            "# Описание PR\n\n_(не задано — заполните вручную при необходимости)_\n",
            encoding="utf-8",
        )
    return path.resolve()


def validate_raw_diff_markers(content: str) -> List[str]:
    """Проверить наличие обязательных маркеров строк в raw_diff (для тестов)."""
    errors: List[str] = []
    if "Всего файлов:" not in content:
        errors.append("missing file count header")
    if "### Файл:" not in content and "Всего файлов: 0" not in content:
        errors.append("missing file section headers")
    return errors
