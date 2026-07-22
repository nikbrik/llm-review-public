"""Опциональный контекст зависимостей: кто использует символы из изменённых файлов (E3 MVP)."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from typing import List, Optional, Set

from llm_git_utils.context.grep import (
    GREP_BATCH_SIZE,
    MAX_CLASS_NAMES_TO_SEARCH,
    _CAMEL_RE,
    _PRIMITIVE_TYPES,
    _chunk_names,
    _read_content_for_extraction,
    detect_git_grep_mode,
)
from llm_git_utils.git.diff_format import FileChange
from llm_git_utils.run.input import is_excluded_context_path
from llm_git_utils.context.search import ripgrep_available, run_search_line_matches

MAX_DEPS_SYMBOLS = 40
MAX_DEPS_FILES_PER_SYMBOL = 8
MAX_DEPS_SNIPPET_LINES = 12
DEPS_BATCH_SIZE = min(25, GREP_BATCH_SIZE)

_DEFINE_RE = re.compile(
    r"^\s*(?:export\s+|public\s+|private\s+|protected\s+|internal\s+|"
    r"abstract\s+|open\s+|sealed\s+|data\s+|fun\s+|func\s+)?"
    r"(?:class|interface|object|struct|enum|typealias|fun|def)\s+(\w+)\b",
    re.MULTILINE,
)


@dataclass
class SymbolUsage:
    """Использование символа в другом файле."""

    symbol: str
    filepath: str
    line_hint: str


def extract_defined_symbols(files: List[FileChange]) -> Set[str]:
    """Имена классов/функций, объявленных в изменённых файлах (HEAD + diff)."""
    symbols: Set[str] = set()
    for fc in files:
        content = _read_content_for_extraction(fc, max_lines=400)
        if not content:
            continue
        for match in _DEFINE_RE.finditer(content):
            name = match.group(1)
            if name and name not in _PRIMITIVE_TYPES and name[0].isupper():
                symbols.add(name)
        for name in _CAMEL_RE.findall(content):
            if name not in _PRIMITIVE_TYPES and len(name) > 2:
                if name[0].isupper():
                    symbols.add(name)
    return symbols


def find_symbol_usages(
    symbol: str,
    skip_files: Set[str],
    *,
    max_files: int = MAX_DEPS_FILES_PER_SYMBOL,
) -> List[SymbolUsage]:
    """Найти файлы, где символ упоминается (git grep), кроме skip_files."""
    usages: List[SymbolUsage] = []
    try:
        result = subprocess.run(
            ["git", "grep", "-n", "-w", symbol, "HEAD"],
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
        )
    except Exception:
        return usages
    if result.returncode != 0 or not result.stdout.strip():
        return usages

    for line in result.stdout.strip().splitlines():
        if len(usages) >= max_files:
            break
        # HEAD:path:lineno:content
        parts = line.split(":", 3)
        if len(parts) < 4:
            continue
        filepath = parts[1].strip()
        if filepath in skip_files or is_excluded_context_path(filepath):
            continue
        lineno = parts[2]
        snippet = parts[3].strip()[:120]
        usages.append(SymbolUsage(symbol=symbol, filepath=filepath, line_hint=f"L{lineno}: {snippet}"))
    return usages


def find_symbol_usages_batched(
    symbols: List[str],
    skip_files: Set[str],
    *,
    max_files: int = MAX_DEPS_FILES_PER_SYMBOL,
    stats: Optional[object] = None,
) -> List[SymbolUsage]:
    """Batched rg/git grep по словам символов (chunks ≤25)."""
    if not symbols:
        return []
    grep_flag, _ = detect_git_grep_mode()
    use_rg = ripgrep_available()
    all_usages: List[SymbolUsage] = []
    batches = 0
    for chunk in _chunk_names(symbols, DEPS_BATCH_SIZE):
        alt = "|".join(re.escape(s) for s in chunk)
        pattern = rf"\b({alt})\b"
        if stats is not None and hasattr(stats, "search_subprocesses"):
            stats.search_subprocesses += 1
        matches, _, ok = run_search_line_matches(
            pattern,
            ["."],
            grep_flag=grep_flag,
            use_rg=use_rg,
        )
        if not ok:
            for symbol in chunk:
                all_usages.extend(find_symbol_usages(symbol, skip_files, max_files=max_files))
            continue
        batches += 1
        by_symbol: dict[str, List[SymbolUsage]] = {s: [] for s in chunk}
        for filepath, content in matches:
            if filepath in skip_files or is_excluded_context_path(filepath):
                continue
            for symbol in chunk:
                if len(by_symbol[symbol]) >= max_files:
                    continue
                if re.search(rf"\b{re.escape(symbol)}\b", content):
                    by_symbol[symbol].append(
                        SymbolUsage(
                            symbol=symbol,
                            filepath=filepath,
                            line_hint=content.strip()[:120],
                        )
                    )
        for symbol in chunk:
            all_usages.extend(by_symbol[symbol][:max_files])
    if stats is not None and hasattr(stats, "batches"):
        stats.batches += batches
    return all_usages


def collect_context_dependencies(
    files: List[FileChange],
    *,
    max_symbols: int = MAX_DEPS_SYMBOLS,
    context_engine: str = "grep",
    ts_index: Optional[object] = None,
    stats: Optional[object] = None,
) -> List[SymbolUsage]:
    """Собрать usages символов из изменённых файлов (callers / references)."""
    from llm_git_utils.context.grep import _effective_context_engine
    from llm_git_utils.context.index_tree_sitter import (
        TreeSitterSymbolIndex,
        build_tree_sitter_index,
    )

    changed_paths = {fc.path for fc in files}
    symbols = sorted(extract_defined_symbols(files))[:max_symbols]
    if not symbols:
        return []
    detect_git_grep_mode()
    effective = _effective_context_engine(context_engine)
    all_usages: List[SymbolUsage] = []

    index = ts_index
    if effective == "tree-sitter":
        if index is None:
            index = build_tree_sitter_index(files, use_cache=True)
        if isinstance(index, TreeSitterSymbolIndex):
            for symbol in symbols:
                all_usages.extend(
                    index.resolve_references(
                        symbol,
                        skip_files=changed_paths,
                        limit=MAX_DEPS_FILES_PER_SYMBOL,
                    )
                )
            if all_usages:
                return all_usages

    return find_symbol_usages_batched(symbols, changed_paths, stats=stats)


def build_context_dependencies_content(usages: List[SymbolUsage]) -> str:
    """Сформировать ``input/context_dependencies.md``."""
    lines: List[str] = [
        "# Контекст: зависимости и использования символов",
        "",
        "Символы из изменённых файлов и места, где они упоминаются в репозитории "
        "(git grep по HEAD). Shallow clone и generated/test пути могут быть неполными.",
        "",
    ]
    if not usages:
        lines.append("_Зависимости не найдены или символы не извлечены._\n")
        return "\n".join(lines)

    by_symbol: dict[str, List[SymbolUsage]] = {}
    for u in usages:
        by_symbol.setdefault(u.symbol, []).append(u)

    for symbol in sorted(by_symbol):
        lines.append(f"## `{symbol}`")
        lines.append("")
        for entry in by_symbol[symbol][:MAX_DEPS_FILES_PER_SYMBOL]:
            lines.append(f"- `{entry.filepath}` — {entry.line_hint}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
