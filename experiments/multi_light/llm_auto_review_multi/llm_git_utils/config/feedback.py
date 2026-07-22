"""Human feedback (feedback.jsonl) load, merge, and prompt injection (E5)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, List, Mapping, Optional, Sequence

from llm_git_utils.config.platform_rules import find_llm_review_config_dir
from prompt_templates.validators import validate_jsonl

FEEDBACK_FILENAME = "feedback.jsonl"
CALIBRATION_VERDICTS = frozenset({"false_positive", "wontfix"})
DEFAULT_FP_LIMIT = 50


@dataclass(frozen=True)
class FeedbackEntry:
    finding_id: str
    verdict: str
    timestamp: str
    comment: str = ""
    run_id: str = ""
    reviewer: str = ""

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> FeedbackEntry:
        return cls(
            finding_id=str(raw["finding_id"]),
            verdict=str(raw["verdict"]),
            timestamp=str(raw["timestamp"]),
            comment=str(raw.get("comment") or ""),
            run_id=str(raw.get("run_id") or ""),
            reviewer=str(raw.get("reviewer") or ""),
        )


def load_feedback_paths(
    search_from: Optional[Path] = None,
    *,
    run_dir: Optional[Path] = None,
) -> List[Path]:
    """Пути к ``feedback.jsonl``: run ``meta/`` затем overlay ``.llm-review/meta/``."""
    paths: List[Path] = []
    if run_dir is not None:
        run_path = Path(run_dir).resolve() / "meta" / FEEDBACK_FILENAME
        if run_path.is_file():
            paths.append(run_path)
    config_dir = find_llm_review_config_dir(search_from or run_dir)
    if config_dir is not None:
        overlay = config_dir / "meta" / FEEDBACK_FILENAME
        if overlay.is_file() and overlay not in paths:
            paths.append(overlay)
    return paths


def _parse_timestamp(value: str) -> datetime:
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return datetime.min


def read_feedback_entries(paths: Sequence[Path]) -> List[FeedbackEntry]:
    """Прочитать все строки из указанных JSONL (без merge)."""
    entries: List[FeedbackEntry] = []
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            if isinstance(data, dict):
                entries.append(FeedbackEntry.from_dict(data))
    return entries


def merge_feedback_entries(
    entries: Iterable[FeedbackEntry],
) -> List[FeedbackEntry]:
    """Дедуп по ``finding_id``; при конфликте побеждает более новый ``timestamp``."""
    by_id: dict[str, FeedbackEntry] = {}
    for entry in entries:
        prev = by_id.get(entry.finding_id)
        if prev is None or _parse_timestamp(entry.timestamp) >= _parse_timestamp(prev.timestamp):
            by_id[entry.finding_id] = entry
    merged = list(by_id.values())
    merged.sort(key=lambda e: (_parse_timestamp(e.timestamp), e.finding_id), reverse=True)
    return merged


def filter_calibration_entries(
    entries: Iterable[FeedbackEntry],
) -> List[FeedbackEntry]:
    """Оставить только ``false_positive`` и ``wontfix`` для inject в промпты."""
    return [e for e in entries if e.verdict in CALIBRATION_VERDICTS]


def validate_feedback_paths(
    paths: Sequence[Path],
    *,
    schema_path: Optional[Path] = None,
) -> List[str]:
    """Валидация JSONL; пустой список = ok."""
    if not paths:
        return []
    if schema_path is None:
        schema_path = Path(__file__).resolve().parent.parent / "schemas" / "feedback.schema.json"
    errors: List[str] = []
    for path in paths:
        for result in validate_jsonl(path, schema_path):
            errors.append(f"{path.name} line {result.line}: {result.message}")
    return errors


def format_known_false_positives(
    entries: Sequence[FeedbackEntry],
    *,
    limit: int = DEFAULT_FP_LIMIT,
) -> str:
    """Markdown-список известных FP/wontfix для подстановки в промпт."""
    if not entries:
        return ""
    lines: List[str] = []
    for entry in list(entries)[:limit]:
        label = "wontfix" if entry.verdict == "wontfix" else "false_positive"
        if entry.comment.strip():
            lines.append(f"- **{entry.finding_id}** ({label}): {entry.comment.strip()}")
        else:
            lines.append(f"- **{entry.finding_id}** ({label})")
    if len(entries) > limit:
        lines.append(f"- _(ещё {len(entries) - limit} записей обрезано)_")
    return "\n".join(lines)


def build_known_fp_body(
    search_from: Path,
    *,
    run_dir: Optional[Path] = None,
    limit: int = DEFAULT_FP_LIMIT,
    validate: bool = True,
) -> str:
    """Собрать тело блока known FP из overlay + run-local feedback."""
    paths = load_feedback_paths(search_from, run_dir=run_dir)
    if not paths:
        return ""
    if validate:
        schema = Path(__file__).resolve().parent.parent.parent / "schemas" / "feedback.schema.json"
        errs = validate_feedback_paths(paths, schema_path=schema)
        if errs:
            raise ValueError("feedback.jsonl validation failed: " + "; ".join(errs[:5]))
    merged = merge_feedback_entries(read_feedback_entries(paths))
    calibration = filter_calibration_entries(merged)
    return format_known_false_positives(calibration, limit=limit)
