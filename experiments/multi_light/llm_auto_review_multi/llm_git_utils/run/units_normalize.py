"""Нормализация mapper/units_detailed.jsonl, если модель скопировала поля structured diff."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

UNITS_REQUIRED: Set[str] = {
    "unit_id",
    "file",
    "kind",
    "intent",
    "old_behavior",
    "new_behavior",
    "expectations",
}

UNITS_ALLOWED: Set[str] = UNITS_REQUIRED | {
    "lines_old",
    "lines_new",
    "intent_gap",
    "risk_tags",
    "snippet",
    "invariants",
}

# Поля из raw_diff / file summary — не из units_detailed.schema.
DIFF_SHAPED_KEYS: Set[str] = {
    "path",
    "old_path",
    "status",
    "language",
    "change_type",
    "description",
    "lines_added",
    "lines_removed",
    "hunks",
    "schema_version",
    "commits",
    "files",
}

_UNIT_ID_RE = re.compile(r"^U-\d{3}$")

_KINDS = frozenset({"meta", "logic", "arch", "naming", "ui", "config", "test", "other"})

_TEST_PATH_RE = re.compile(
    r"(^|/)(test|tests|__tests__)/|_test\.|\.test\.|Test\.java$|Tests\.",
    re.IGNORECASE,
)
_CONFIG_PATH_RE = re.compile(
    r"\.(ya?ml|toml|ini|properties|env\.example)$|(^|/)(config|configs|\.github/workflows)/",
    re.IGNORECASE,
)
_UI_PATH_RE = re.compile(r"\.(xml|storyboard|xib|layout\.xml)$", re.IGNORECASE)
_ARCH_PATH_RE = re.compile(
    r"(^|/)(api|interface|proto|contract)s?/|\.proto$|Interface\.java$",
    re.IGNORECASE,
)


def _coerce_kind(item: Dict[str, Any], file_path: str) -> str:
    raw = item.get("kind") or item.get("change_type")
    if isinstance(raw, str) and raw in _KINDS:
        return raw
    if _TEST_PATH_RE.search(file_path):
        return "test"
    if _CONFIG_PATH_RE.search(file_path):
        return "config"
    if _UI_PATH_RE.search(file_path):
        return "ui"
    if _ARCH_PATH_RE.search(file_path):
        return "arch"
    return "logic"


def _line_stats(item: Dict[str, Any]) -> tuple[str, str]:
    added = item.get("lines_added")
    removed = item.get("lines_removed")
    lines_new = str(item.get("lines_new") or "").strip()
    lines_old = str(item.get("lines_old") or "").strip()
    if not lines_new and added is not None:
        lines_new = f"+{added}" if int(added or 0) > 0 else ""
    if not lines_old and removed is not None:
        lines_old = f"-{removed}" if int(removed or 0) > 0 else ""
    return lines_old, lines_new


def _behavior_pair(item: Dict[str, Any], status: str, description: str) -> tuple[str, str]:
    old_b = str(item.get("old_behavior") or "").strip()
    new_b = str(item.get("new_behavior") or "").strip()
    if old_b and new_b:
        return old_b, new_b

    status_l = (status or "modified").lower()
    desc = description.strip()
    if status_l == "added":
        return (
            old_b or "file or symbol did not exist in the base revision",
            new_b or desc or "new content introduced in this change",
        )
    if status_l in ("deleted", "removed"):
        return (
            old_b or desc or "content present in the base revision",
            new_b or "removed in this change",
        )
    if status_l in ("renamed", "rename"):
        old_path = str(item.get("old_path") or "").strip()
        new_path = str(item.get("path") or item.get("file") or "").strip()
        return (
            old_b or (f"file was at {old_path}" if old_path else "prior path in base revision"),
            new_b or (f"file is at {new_path}" if new_path else "renamed in this change"),
        )
    return (
        old_b or "behavior before this diff hunk (see removed/context lines in raw diff)",
        new_b or desc or "behavior after this diff hunk (see added/context lines in raw diff)",
    )


def _default_expectations(item: Dict[str, Any], file_path: str, intent: str) -> List[str]:
    raw = item.get("expectations")
    if isinstance(raw, list):
        cleaned = [str(x).strip() for x in raw if str(x).strip()]
        if cleaned:
            return cleaned[:5]
    intent_s = intent.strip()
    if intent_s:
        return [
            f"implementation in {file_path} matches intent: {intent_s}",
            "no regression on primary paths affected by this change",
        ]
    return [
        f"change in {file_path} preserves intended behavior",
        "edge cases visible in the diff remain handled",
    ]


def _expand_diff_shaped_records(item: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Развернуть корень raw_diff или массив files[] в список file-shaped dict."""
    files = item.get("files")
    if isinstance(files, list):
        expanded: List[Dict[str, Any]] = []
        for entry in files:
            if isinstance(entry, dict) and (
                entry.get("path") or entry.get("status") or entry.get("description")
            ):
                expanded.append(entry)
        if expanded:
            return expanded
    return [item]


def needs_units_normalization(item: Dict[str, Any]) -> bool:
    """True, если запись похожа на structured diff или не соответствует units schema."""
    if isinstance(item.get("files"), list):
        return True
    if item.get("schema_version") is not None and not str(item.get("unit_id") or "").strip():
        return True
    if not str(item.get("unit_id") or "").strip():
        return True
    if not str(item.get("file") or "").strip() and str(item.get("path") or "").strip():
        return True
    if DIFF_SHAPED_KEYS.intersection(item):
        return True
    for key in UNITS_REQUIRED:
        if key not in item:
            return True
    if set(item) - UNITS_ALLOWED:
        return True
    kind = item.get("kind")
    if not isinstance(kind, str) or kind not in _KINDS:
        return True
    expectations = item.get("expectations")
    if not isinstance(expectations, list) or not expectations:
        return True
    return False


def normalize_unit_record(
    item: Dict[str, Any],
    *,
    unit_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Привести одну запись к units_detailed.schema (best-effort)."""
    file_path = str(item.get("file") or item.get("path") or "").strip()
    status = str(item.get("status") or "").strip()
    description = str(
        item.get("description") or item.get("intent") or item.get("summary") or "",
    ).strip()
    intent = str(item.get("intent") or description or f"change in {file_path}").strip()
    old_behavior, new_behavior = _behavior_pair(item, status, description)
    lines_old, lines_new = _line_stats(item)

    out: Dict[str, Any] = {
        "unit_id": str(unit_id or item.get("unit_id") or "").strip(),
        "file": file_path,
        "kind": _coerce_kind(item, file_path),
        "intent": intent,
        "old_behavior": old_behavior,
        "new_behavior": new_behavior,
        "expectations": _default_expectations(item, file_path, intent),
        "intent_gap": str(item.get("intent_gap") or "").strip(),
    }
    if lines_old:
        out["lines_old"] = lines_old
    if lines_new:
        out["lines_new"] = lines_new

    risk_tags = item.get("risk_tags")
    if isinstance(risk_tags, list) and risk_tags:
        out["risk_tags"] = [str(t) for t in risk_tags if str(t).strip()]

    snippet = str(item.get("snippet") or "").strip()
    if snippet:
        out["snippet"] = snippet

    invariants = item.get("invariants")
    if isinstance(invariants, list):
        inv = [str(x).strip() for x in invariants if str(x).strip()]
        if inv:
            out["invariants"] = inv[:5]

    return out


def _assign_unit_ids(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Пронумеровать U-001..; сохранить уникальные unit_id; заполнить пустые."""
    used: Set[str] = set()
    result: List[Dict[str, Any]] = []
    next_num = 1
    for it in items:
        uid = str(it.get("unit_id") or "").strip()
        if uid and uid not in used:
            used.add(uid)
            result.append(it)
            continue
        while f"U-{next_num:03d}" in used:
            next_num += 1
        assigned = f"U-{next_num:03d}"
        used.add(assigned)
        next_num += 1
        copy = dict(it)
        copy["unit_id"] = assigned
        result.append(copy)
    return result


def _ensure_meta_unit(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if any(str(it.get("unit_id")) == "U-000" for it in items):
        return items
    files = sorted({str(it.get("file") or "") for it in items if str(it.get("file") or "")})
    meta = {
        "unit_id": "U-000",
        "file": "__meta__",
        "kind": "meta",
        "intent": "PR scope (auto-normalized from diff-shaped mapper output)",
        "old_behavior": "n/a",
        "new_behavior": "n/a",
        "expectations": [
            "downstream agents treat per-file units as authoritative for this run",
            "re-run @mapper if semantic old/new behavior is required",
        ],
        "intent_gap": "mapper output was diff-shaped; units normalized at gate",
    }
    if files:
        meta["intent"] = f"PR touches {len(files)} file(s): " + ", ".join(files[:8])
        if len(files) > 8:
            meta["intent"] += f" (+{len(files) - 8} more)"
    return [meta] + items


def normalize_units_jsonl_text(text: str) -> tuple[str, int]:
    """Нормализовать JSONL; вернуть (новый текст, число изменённых строк)."""
    parsed: List[Dict[str, Any]] = []
    changed = 0
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        item: Any = json.loads(stripped)
        if not isinstance(item, dict):
            parsed.append(
                {
                    "unit_id": "",
                    "file": "",
                    "kind": "other",
                    "intent": "",
                    "old_behavior": "",
                    "new_behavior": "",
                    "expectations": ["n/a"],
                },
            )
            continue
        candidates = _expand_diff_shaped_records(item)
        for chunk in candidates:
            row = dict(chunk)
            if needs_units_normalization(row):
                row = normalize_unit_record(row)
                changed += 1
            parsed.append(row)

    if not parsed:
        return text, 0

    if changed:
        parsed = _assign_unit_ids(parsed)
        parsed = _ensure_meta_unit(parsed)

    lines_out = [
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in parsed
    ]
    return "\n".join(lines_out) + "\n", changed


def normalize_units_jsonl_file(path: Path) -> int:
    """In-place нормализация файла. Возвращает число изменённых строк."""
    if not path.is_file():
        return 0
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return 0
    new_text, changed = normalize_units_jsonl_text(text)
    if changed:
        path.write_text(new_text, encoding="utf-8")
    return changed
