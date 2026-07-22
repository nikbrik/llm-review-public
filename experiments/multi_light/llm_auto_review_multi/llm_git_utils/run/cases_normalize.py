"""Нормализация prosecution/defense JSONL, если модель скопировала формат findings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Set

Position = Literal["prosecution", "defense"]

PROSECUTION_ALLOWED: Set[str] = {
    "finding_id",
    "position",
    "argument",
    "scenario",
    "why_bug",
    "updated_severity",
    "updated_confidence",
}

DEFENSE_ALLOWED: Set[str] = {
    "finding_id",
    "position",
    "argument",
    "alternative_explanation",
    "why_not_bug",
    "recommended_verdict",
}

FINDINGS_SHAPED_KEYS: Set[str] = {
    "case_id",
    "prosecutor",
    "title",
    "severity",
    "confidence",
    "bug_type",
    "mechanism",
    "evidence",
    "impact",
    "remediation",
    "status",
    "unit_id",
    "agent",
    "expectation_broken",
}

_SEVERITY = frozenset({"critical", "major", "minor", "info"})
_CONFIDENCE = frozenset({"high", "medium", "low"})
_VERDICT = frozenset({"confirmed", "dismissed", "needs_more_info"})


def _coerce_enum(value: Any, allowed: Iterable[str], default: str) -> str:
    if isinstance(value, str) and value in allowed:
        return value
    return default


def _join_parts(item: Dict[str, Any], keys: Iterable[str]) -> str:
    parts: List[str] = []
    for key in keys:
        val = item.get(key)
        if val is None:
            continue
        text = str(val).strip()
        if text:
            parts.append(text)
    return "; ".join(parts)


def needs_cases_normalization(item: Dict[str, Any], position: Position) -> bool:
    """True, если запись похожа на findings или не соответствует cases.schema."""
    allowed = PROSECUTION_ALLOWED if position == "prosecution" else DEFENSE_ALLOWED
    if item.get("position") != position:
        return True
    if not str(item.get("argument") or "").strip():
        return True
    if FINDINGS_SHAPED_KEYS.intersection(item):
        return True
    if set(item) - allowed:
        return True
    return False


def normalize_prosecution_record(item: Dict[str, Any]) -> Dict[str, str]:
    finding_id = str(item.get("finding_id") or item.get("case_id") or "").strip()
    argument = str(item.get("argument") or "").strip()
    if not argument:
        argument = _join_parts(
            item,
            ("title", "mechanism", "evidence", "expectation_broken", "impact"),
        )
    scenario = str(item.get("scenario") or item.get("impact") or "").strip()
    why_bug = str(
        item.get("why_bug") or item.get("remediation") or item.get("impact") or argument,
    ).strip()
    return {
        "finding_id": finding_id,
        "position": "prosecution",
        "argument": argument,
        "scenario": scenario or argument,
        "why_bug": why_bug or argument,
        "updated_severity": _coerce_enum(
            item.get("updated_severity") or item.get("severity"),
            _SEVERITY,
            "major",
        ),
        "updated_confidence": _coerce_enum(
            item.get("updated_confidence") or item.get("confidence"),
            _CONFIDENCE,
            "medium",
        ),
    }


def normalize_defense_record(item: Dict[str, Any]) -> Dict[str, str]:
    finding_id = str(item.get("finding_id") or item.get("case_id") or "").strip()
    argument = str(item.get("argument") or "").strip()
    if not argument:
        argument = _join_parts(
            item,
            ("title", "mechanism", "evidence", "alternative_explanation", "why_not_bug"),
        )
    alt = str(
        item.get("alternative_explanation")
        or item.get("mechanism")
        or item.get("evidence")
        or "",
    ).strip()
    why_not = str(
        item.get("why_not_bug") or item.get("remediation") or item.get("impact") or argument,
    ).strip()
    verdict = _coerce_enum(
        item.get("recommended_verdict") or item.get("status"),
        _VERDICT,
        "needs_more_info",
    )
    if verdict not in _VERDICT:
        verdict = "needs_more_info"
    return {
        "finding_id": finding_id,
        "position": "defense",
        "argument": argument,
        "alternative_explanation": alt or argument,
        "why_not_bug": why_not or argument,
        "recommended_verdict": verdict,
    }


def normalize_case_record(item: Dict[str, Any], position: Position) -> Dict[str, str]:
    if position == "prosecution":
        return normalize_prosecution_record(item)
    return normalize_defense_record(item)


def normalize_cases_jsonl_text(text: str, position: Position) -> tuple[str, int]:
    """Нормализовать JSONL; вернуть (новый текст, число изменённых строк)."""
    lines_out: List[str] = []
    changed = 0
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        item: Any = json.loads(stripped)
        if not isinstance(item, dict):
            lines_out.append(stripped)
            continue
        if needs_cases_normalization(item, position):
            item = normalize_case_record(item, position)
            changed += 1
        lines_out.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines_out) + ("\n" if lines_out else ""), changed


def normalize_cases_jsonl_file(path: Path, position: Position) -> int:
    """In-place нормализация файла. Возвращает число изменённых строк."""
    if not path.is_file():
        return 0
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return 0
    new_text, changed = normalize_cases_jsonl_text(text, position)
    if changed:
        path.write_text(new_text, encoding="utf-8")
    return changed
