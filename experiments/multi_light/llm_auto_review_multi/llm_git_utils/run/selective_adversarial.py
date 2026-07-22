"""Selective prosecutor/defender scope (PRIORITY_N)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from llm_git_utils.run.state import set_step_status, write_step_status

ADVERSARIAL_SCOPE_FILENAME = "adversarial_scope.json"
SCOPE_CRITERIA_VERSION = 1

SEVERITY_RANK = {
    "info": 0,
    "minor": 1,
    "medium": 2,
    "major": 3,
    "critical": 4,
}

# CLI ``--adversarial-min-severity``: минимальный rank severity для отбора по severity
MIN_SEVERITY_TO_RANK = {
    "info": 0,
    "minor": 1,
    "medium": 3,
    "major": 3,
    "critical": 4,
}


@dataclass(frozen=True)
class AdversarialScope:
    mode: str
    finding_ids: List[str]
    criteria_version: int = SCOPE_CRITERIA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "finding_ids": list(self.finding_ids),
            "criteria_version": self.criteria_version,
        }


def _read_findings_jsonl(path: Path) -> List[dict[str, Any]]:
    if not path.is_file():
        return []
    items: List[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        data = json.loads(line)
        if isinstance(data, dict):
            items.append(data)
    return items


def finding_in_adversarial_scope(
    finding: Mapping[str, Any],
    *,
    min_severity: str = "medium",
) -> bool:
    """Детерминированный фильтр v1 для selective prosecutor/defender."""
    min_rank = MIN_SEVERITY_TO_RANK.get(min_severity, MIN_SEVERITY_TO_RANK["medium"])
    severity = str(finding.get("severity") or "")
    if SEVERITY_RANK.get(severity, -1) >= min_rank:
        return True

    for field in ("truth_table_row", "logic_table_ref"):
        val = finding.get(field)
        if val is not None and str(val).strip():
            return True

    evidence = str(finding.get("evidence") or "")
    mechanism = str(finding.get("mechanism") or "")
    if (
        "case:" in evidence
        or "case:" in mechanism
        or "trace:" in evidence
        or "trace:" in mechanism
    ):
        return True

    tags = finding.get("tags")
    if isinstance(tags, list) and any(
        str(t).lower() in ("security", "concurrency") for t in tags
    ):
        return True

    return False


def build_adversarial_scope(
    findings_paths: Sequence[Path],
    *,
    mode: str = "selective",
    min_severity: str = "medium",
) -> AdversarialScope:
    """Собрать scope из logic + architecture findings."""
    if mode != "selective":
        all_ids: List[str] = []
        for path in findings_paths:
            for item in _read_findings_jsonl(path):
                fid = item.get("finding_id")
                if fid and str(fid) not in all_ids:
                    all_ids.append(str(fid))
        return AdversarialScope(mode="full", finding_ids=all_ids)

    selected: List[str] = []
    for path in findings_paths:
        for item in _read_findings_jsonl(path):
            fid = item.get("finding_id")
            if not fid:
                continue
            fid_s = str(fid)
            if fid_s in selected:
                continue
            if finding_in_adversarial_scope(item, min_severity=min_severity):
                selected.append(fid_s)
    return AdversarialScope(mode="selective", finding_ids=selected)


def adversarial_scope_path(run_dir: Path) -> Path:
    return run_dir.resolve() / "meta" / ADVERSARIAL_SCOPE_FILENAME


def write_adversarial_scope(run_dir: Path, scope: AdversarialScope) -> Path:
    path = adversarial_scope_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(scope.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path.resolve()


def read_adversarial_scope(run_dir: Path) -> Optional[AdversarialScope]:
    path = adversarial_scope_path(run_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict):
        return None
    ids = data.get("finding_ids")
    if not isinstance(ids, list):
        return None
    return AdversarialScope(
        mode=str(data.get("mode") or "selective"),
        finding_ids=[str(x) for x in ids],
        criteria_version=int(data.get("criteria_version", SCOPE_CRITERIA_VERSION)),
    )


def build_and_write_adversarial_scope(
    run_dir: Path,
    *,
    mode: str = "selective",
    min_severity: str = "medium",
) -> Path:
    """Построить ``meta/adversarial_scope.json`` из findings в run directory."""
    root = run_dir.resolve()
    paths = [
        root / "logic" / "findings_logic.jsonl",
        root / "architecture" / "findings_arch.jsonl",
    ]
    scope = build_adversarial_scope(paths, mode=mode, min_severity=min_severity)
    return write_adversarial_scope(root, scope)


def mark_adversarial_steps_from_scope(run_dir: Path) -> None:
    """При пустом selective scope — prosecutor/defender → ``skipped``."""
    scope = read_adversarial_scope(run_dir)
    if scope is None or scope.mode != "selective" or scope.finding_ids:
        return
    write_step_status(
        run_dir,
        {"prosecutor": "skipped", "defender": "skipped"},
    )


def resolve_adversarial_settings(run_dir: Path) -> tuple[str, str]:
    """Режим из ``meta/run_config.json`` или дефолты (selective / medium)."""
    mode = "selective"
    min_severity = "medium"
    config_path = run_dir.resolve() / "meta" / "run_config.json"
    if config_path.is_file():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if isinstance(data.get("adversarial"), str):
                    mode = data["adversarial"]
                if isinstance(data.get("adversarial_min_severity"), str):
                    min_severity = data["adversarial_min_severity"]
        except (json.JSONDecodeError, OSError):
            pass
    return mode, min_severity


def sync_adversarial_scope_after_reviewers(
    run_dir: Path,
    *,
    mode: str = "selective",
    min_severity: str = "medium",
) -> Optional[Path]:
    """После logic+architecture: построить scope и при пустом списке пропустить P/D."""
    if mode != "selective":
        return None
    path = build_and_write_adversarial_scope(
        run_dir,
        mode=mode,
        min_severity=min_severity,
    )
    mark_adversarial_steps_from_scope(run_dir)
    return path


def ensure_adversarial_scope(
    run_dir: Path,
    *,
    mode: Optional[str] = None,
    min_severity: Optional[str] = None,
) -> Optional[Path]:
    """Создать scope при selective, если файла ещё нет (перед P/D или рендером)."""
    resolved_mode, resolved_min = resolve_adversarial_settings(run_dir)
    mode = mode or resolved_mode
    min_severity = min_severity or resolved_min
    if mode != "selective":
        return None
    if adversarial_scope_path(run_dir).is_file():
        mark_adversarial_steps_from_scope(run_dir)
        return adversarial_scope_path(run_dir)
    return sync_adversarial_scope_after_reviewers(
        run_dir,
        mode=mode,
        min_severity=min_severity,
    )


def scope_ids_for_prompt(run_dir: Path) -> str:
    """Строка id для подстановки в промпт (пусто = full mode / нет файла)."""
    scope = read_adversarial_scope(run_dir)
    if scope is None:
        mode, _ = resolve_adversarial_settings(run_dir)
        if mode != "selective":
            return ""
        return "(scope not built yet — run --finalize-step architecture or --build-adversarial-scope)"
    if scope.mode != "selective":
        return ""
    if not scope.finding_ids:
        return "(none — skip prosecutor and defender steps)"
    return ", ".join(scope.finding_ids)
