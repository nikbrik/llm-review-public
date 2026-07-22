"""Нормализация logic/architecture findings JSONL (review-shaped → findings.schema)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Set

AgentName = Literal["logic_reviewer", "architecture_reviewer", "consolidated_reviewer"]

FINDINGS_ALLOWED: Set[str] = {
    "finding_id",
    "unit_id",
    "agent",
    "title",
    "severity",
    "confidence",
    "expectation_broken",
    "mechanism",
    "evidence",
    "status",
}

# Поля из упрощённого «code review» формата — не из findings.schema.
REVIEW_SHAPED_KEYS: Set[str] = {
    "category",
    "description",
    "suggested_fix",
    "impact",
    "remediation",
    "bug_type",
    "recommendation",
    "fix",
    "location",
    "file",
    "line",
}

_SEVERITY = frozenset({"critical", "major", "minor", "info"})
_CONFIDENCE = frozenset({"high", "medium", "low"})
_STATUS = frozenset({"open", "disputed", "confirmed", "dismissed"})

_FINDING_ID_RE = re.compile(r"^F-[LA]\d{3}$", re.IGNORECASE)


def _coerce_enum(value: Any, allowed: Iterable[str], default: str) -> str:
    if isinstance(value, str) and value in allowed:
        return value
    return default


def _first_sentence(text: str, max_len: int = 200) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    for sep in (". ", ".\n", "\n"):
        if sep in stripped:
            head = stripped.split(sep, 1)[0].strip()
            if head:
                return head[:max_len]
    return stripped[:max_len]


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


def needs_findings_normalization(item: Dict[str, Any]) -> bool:
    """True, если запись не соответствует findings.schema."""
    if REVIEW_SHAPED_KEYS.intersection(item):
        return True
    if set(item) - FINDINGS_ALLOWED:
        return True
    for key in FINDINGS_ALLOWED:
        if not str(item.get(key) or "").strip():
            return True
    agent = item.get("agent")
    if agent not in ("logic_reviewer", "architecture_reviewer", "consolidated_reviewer"):
        return True
    status = item.get("status")
    if status not in _STATUS:
        return True
    return False


def _default_finding_id(item: Dict[str, Any], default_agent: AgentName, index: int) -> str:
    raw = str(item.get("finding_id") or item.get("case_id") or "").strip().upper()
    if _FINDING_ID_RE.match(raw):
        return raw
    prefix = "F-A" if default_agent == "architecture_reviewer" else "F-L"
    if default_agent == "consolidated_reviewer":
        prefix = "F-L"
    return f"{prefix}{index:03d}"


def normalize_finding_record(
    item: Dict[str, Any],
    *,
    default_agent: AgentName,
    line_index: int = 1,
) -> Dict[str, str]:
    """Привести одну запись к findings.schema."""
    agent_raw = str(item.get("agent") or default_agent).strip()
    agent: AgentName
    if agent_raw in ("logic_reviewer", "architecture_reviewer", "consolidated_reviewer"):
        agent = agent_raw  # type: ignore[assignment]
    else:
        agent = default_agent

    description = str(item.get("description") or "").strip()
    category = str(item.get("category") or item.get("bug_type") or "").strip()
    suggested_fix = str(item.get("suggested_fix") or item.get("remediation") or item.get("fix") or "").strip()

    title = str(item.get("title") or "").strip()
    if not title:
        title = _first_sentence(description) or _first_sentence(category) or "Architectural finding"

    expectation_broken = str(item.get("expectation_broken") or "").strip()
    if not expectation_broken:
        if category:
            expectation_broken = f"{category}: architectural or layer rule violated"
        elif description:
            expectation_broken = _first_sentence(description, max_len=240)
        else:
            expectation_broken = title

    mechanism = str(item.get("mechanism") or "").strip()
    if not mechanism:
        mechanism = description or _join_parts(item, ("impact", "category"))
    if suggested_fix and suggested_fix not in mechanism:
        mechanism = f"{mechanism}; suggested fix: {suggested_fix}".strip("; ")

    evidence = str(item.get("evidence") or "").strip()
    if not evidence:
        loc = _join_parts(item, ("file", "location", "line"))
        if loc and description:
            evidence = f"{loc}: {description}"
        elif description:
            evidence = description
        elif mechanism:
            evidence = mechanism
        else:
            evidence = title

    finding_id = _default_finding_id(item, agent, line_index)
    unit_id = str(item.get("unit_id") or "").strip()

    return {
        "finding_id": finding_id,
        "unit_id": unit_id,
        "agent": agent,
        "title": title,
        "severity": _coerce_enum(item.get("severity"), _SEVERITY, "major"),
        "confidence": _coerce_enum(item.get("confidence"), _CONFIDENCE, "medium"),
        "expectation_broken": expectation_broken,
        "mechanism": mechanism or expectation_broken,
        "evidence": evidence,
        "status": _coerce_enum(item.get("status"), _STATUS, "open"),
    }


def normalize_findings_jsonl_text(
    text: str,
    *,
    default_agent: AgentName,
) -> tuple[str, int]:
    """Нормализовать JSONL; вернуть (новый текст, число изменённых строк)."""
    lines_out: List[str] = []
    changed = 0
    line_index = 0
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        line_index += 1
        item: Any = json.loads(stripped)
        if not isinstance(item, dict):
            lines_out.append(stripped)
            continue
        if needs_findings_normalization(item):
            item = normalize_finding_record(
                item,
                default_agent=default_agent,
                line_index=line_index,
            )
            changed += 1
        else:
            item = {k: str(item[k]) for k in FINDINGS_ALLOWED if k in item}
        lines_out.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines_out) + ("\n" if lines_out else ""), changed


def normalize_findings_jsonl_file(path: Path, *, default_agent: AgentName) -> int:
    """In-place нормализация файла. Возвращает число изменённых строк."""
    if not path.is_file():
        return 0
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return 0
    new_text, changed = normalize_findings_jsonl_text(text, default_agent=default_agent)
    if changed:
        path.write_text(new_text, encoding="utf-8")
    return changed
