"""Semantic post-step checks for mapper and logic (multi pipeline)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

_INTELLECT_TAGS = frozenset(
    {
        "truth_table_required",
        "pairwise_table",
        "execution_trace_required",
        "state_transition_required",
    }
)

_LOGIC_KINDS = frozenset({"logic", "ui", "config"})

# Ветвление: if / else if / when ( — минимум для «нужна таблица».
_BRANCH_RE = re.compile(r"(?i)\b(?:else\s+if|if|when)\s*\(")

_ACCESS_NAMES = re.compile(
    r"(?i)\b(hasAccess|isAllowed|isEnabled|isAvailable\w*|isPremium|accessCondition|"
    r"allowsAccess\w*|availableForPremium|hasEntitlement)\b",
)


def _read_jsonl(path: Path) -> List[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: List[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        data = json.loads(line)
        if isinstance(data, dict):
            rows.append(data)
    return rows


def _risk_tags(unit: Mapping[str, Any]) -> set[str]:
    tags = unit.get("risk_tags")
    if not isinstance(tags, list):
        return set()
    return {str(t) for t in tags}


def _snippet(unit: Mapping[str, Any]) -> str:
    return str(unit.get("snippet") or "")


def _branch_count(snippet: str) -> int:
    return len(_BRANCH_RE.findall(snippet))


def _snippet_suggests_truth_table(unit: Mapping[str, Any]) -> bool:
    tags = _risk_tags(unit)
    if tags & {"truth_table_required", "pairwise_table"}:
        return False
    snippet = _snippet(unit)
    if not snippet.strip():
        return False
    if _branch_count(snippet) >= 2:
        return True
    if "else if" in snippet.lower() and tags & {"access", "feature_flag", "if_else"}:
        return True
    if tags & {"access", "feature_flag"} and snippet.lower().count("if ") >= 1:
        if "else" in snippet.lower():
            return True
    return False


def _access_snippet_missing_use(unit: Mapping[str, Any]) -> bool:
    tags = _risk_tags(unit)
    if "access" not in tags:
        return False
    snippet = _snippet(unit)
    if not snippet.strip():
        return False
    names = _ACCESS_NAMES.findall(snippet)
    if not names:
        return False
    # Один идентификатор и одно условие — вероятно только DEF.
    unique = {n.lower() for n in names}
    if len(unique) >= 2:
        return False
    if _branch_count(snippet) >= 2:
        return False
    if re.search(r"(?i)(?:val|var)\s+" + re.escape(list(unique)[0]), snippet):
        if not re.search(
            r"(?i)(?:if|when|return)\s*\(?\s*!?\s*" + re.escape(list(unique)[0]),
            snippet,
        ):
            return True
    return False


def _intent_gap_missing(unit: Mapping[str, Any]) -> bool:
    tags = _risk_tags(unit)
    if not tags & {"access", "feature_flag", "navigation"}:
        return False
    gap = str(unit.get("intent_gap") or "").strip()
    if gap:
        return False
    old_b = str(unit.get("old_behavior") or "").strip().lower()
    new_b = str(unit.get("new_behavior") or "").strip().lower()
    if not old_b or not new_b:
        return False
    if old_b == new_b:
        return False
    inv = unit.get("invariants")
    if isinstance(inv, list) and len(inv) > 0:
        return False
    return True


def validate_mapper_semantics(run_dir: Path) -> List[str]:
    """Смысловые проверки ``mapper/units_detailed.jsonl``."""
    errors: List[str] = []
    units_path = run_dir.resolve() / "mapper" / "units_detailed.jsonl"
    units = _read_jsonl(units_path)
    if not units:
        errors.append("mapper/units_detailed.jsonl: empty or missing")
        return errors

    logic_units = 0
    for unit in units:
        uid = str(unit.get("unit_id") or "")
        kind = str(unit.get("kind") or "")
        if kind == "meta" or uid == "U-000":
            continue
        if kind in _LOGIC_KINDS:
            logic_units += 1

        if _snippet_suggests_truth_table(unit):
            errors.append(
                f"mapper/units_detailed.jsonl {uid}: snippet has 2+ branches / flag "
                f"branching but missing truth_table_required in risk_tags",
            )

        if _access_snippet_missing_use(unit):
            errors.append(
                f"mapper/units_detailed.jsonl {uid}: access unit snippet likely missing "
                f"USE sites (only DEF?); include all if/when/return with same boolean",
            )

        if _intent_gap_missing(unit):
            errors.append(
                f"mapper/units_detailed.jsonl {uid}: old_behavior != new_behavior on "
                f"access/feature_flag/navigation but intent_gap empty and no invariants",
            )

        tags = _risk_tags(unit)
        if "pairwise_table" in tags and "truth_table_required" not in tags:
            errors.append(
                f"mapper/units_detailed.jsonl {uid}: pairwise_table without "
                f"truth_table_required",
            )
        if "execution_trace_required" in tags and "truth_table_required" in tags:
            errors.append(
                f"mapper/units_detailed.jsonl {uid}: must not combine "
                f"truth_table_required and execution_trace_required",
            )

    scope_path = run_dir / "mapper" / "review_scope.md"
    if logic_units > 0 and scope_path.is_file():
        scope = scope_path.read_text(encoding="utf-8").lower()
        tagged = [
            str(u.get("unit_id"))
            for u in units
            if _risk_tags(u) & _INTELLECT_TAGS
        ]
        if tagged and not any(tid.lower() in scope for tid in tagged):
            errors.append(
                "mapper/review_scope.md: should list unit_ids with intellect tags "
                f"(e.g. {', '.join(tagged[:5])})",
            )

    return errors


def _finding_covers_unit(
    finding: Mapping[str, Any],
    unit_id: str,
) -> bool:
    if str(finding.get("unit_id") or "") != unit_id:
        return False
    blob = " ".join(
        str(finding.get(k) or "")
        for k in ("evidence", "mechanism", "title", "expectation_broken")
    )
    return any(
        p in blob
        for p in ("case:", "trace:", "invariant:", "transition:", "boundary:", "pattern:")
    )


def validate_logic_semantics(run_dir: Path) -> List[str]:
    """Смысловые проверки ``logic/findings_logic.jsonl`` vs mapper units."""
    errors: List[str] = []
    units = _read_jsonl(run_dir / "mapper" / "units_detailed.jsonl")
    findings = _read_jsonl(run_dir / "logic" / "findings_logic.jsonl")

    intellect_units: List[dict[str, Any]] = []
    for unit in units:
        if str(unit.get("kind") or "") == "meta":
            continue
        if _risk_tags(unit) & _INTELLECT_TAGS:
            intellect_units.append(unit)

    if intellect_units and not findings:
        ids = ", ".join(str(u.get("unit_id")) for u in intellect_units[:8])
        errors.append(
            "logic/findings_logic.jsonl: empty but mapper has intellect-tagged units "
            f"({ids}{'…' if len(intellect_units) > 8 else ''}); "
            "logic must run tables/trace/invariants or document no mismatch",
        )
        return errors

    for unit in intellect_units:
        uid = str(unit.get("unit_id") or "")
        tags = _risk_tags(unit)
        unit_findings = [f for f in findings if str(f.get("unit_id") or "") == uid]
        if not unit_findings:
            errors.append(
                f"logic/findings_logic.jsonl: no finding for intellect-tagged unit {uid}",
            )
            continue
        if "truth_table_required" in tags or "pairwise_table" in tags:
            if not any(_finding_covers_unit(f, uid) for f in unit_findings):
                errors.append(
                    f"logic/findings_logic.jsonl: unit {uid} has truth_table_required "
                    f"but no finding with case:/trace:/invariant:/transition:/boundary:",
                )

    return errors


def validate_step_semantics(run_dir: Path, step: str) -> List[str]:
    if step == "mapper":
        return validate_mapper_semantics(run_dir)
    if step == "logic":
        return validate_logic_semantics(run_dir)
    return []
