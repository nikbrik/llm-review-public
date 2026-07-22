#!/usr/bin/env python3
"""Generated git-repo lab for exercising LLM Auto Review scenarios."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = WORKSPACE_ROOT / "repo"
LAB_SOURCE_ROOT = REPO_ROOT / "review_lab"
SCENARIOS_ROOT = LAB_SOURCE_ROOT / "scenarios"
DEFAULT_LAB_ROOT = WORKSPACE_ROOT / ".review-lab"
DEFAULT_USER_NAME = "Review Lab"
DEFAULT_USER_EMAIL = "review-lab@example.test"


class LabError(RuntimeError):
    """User-facing review lab error."""


@dataclass(frozen=True)
class LabCase:
    id: str
    branch: str
    parent: str
    start: str
    tags: tuple[str, ...]
    oracle_path: Optional[Path]
    commits: tuple[Mapping[str, Any], ...]
    title: str = ""
    expected_outcome: str = ""
    review: bool = True
    update_existing: bool = False


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    base_branch: str
    target_repo: str
    source_dir: Path
    cases: tuple[LabCase, ...]

    def case_by_id(self, case_id: str) -> LabCase:
        for case in self.cases:
            if case.id == case_id:
                return case
        raise LabError(f"Unknown case '{case_id}' for scenario '{self.id}'")


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise LabError(f"Missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise LabError(f"Invalid JSON in {path}: {exc}") from exc


def load_scenario(scenario_id: str, scenarios_root: Path = SCENARIOS_ROOT) -> Scenario:
    source_dir = scenarios_root / scenario_id
    manifest_path = source_dir / "scenario.json"
    manifest = _load_json(manifest_path)

    required = {"id", "title", "base_branch", "target_repo", "cases"}
    missing = sorted(required - set(manifest))
    if missing:
        raise LabError(f"{manifest_path} missing keys: {', '.join(missing)}")
    if manifest["id"] != scenario_id:
        raise LabError(f"{manifest_path} id '{manifest['id']}' != '{scenario_id}'")

    cases: list[LabCase] = []
    seen: set[str] = set()
    for item in manifest["cases"]:
        for key in ("id", "branch", "parent", "commits"):
            if key not in item:
                raise LabError(f"Case in {manifest_path} missing key '{key}'")
        case_id = str(item["id"])
        if case_id in seen:
            raise LabError(f"Duplicate case id '{case_id}' in {manifest_path}")
        seen.add(case_id)
        review = bool(item.get("review", True))
        if review and "oracle" not in item:
            raise LabError(f"Review case '{case_id}' in {manifest_path} missing key 'oracle'")
        commits = tuple(item["commits"])
        if not commits and review:
            raise LabError(f"Case '{case_id}' has no commits")
        cases.append(
            LabCase(
                id=case_id,
                title=str(item.get("title", "")),
                branch=str(item["branch"]),
                parent=str(item["parent"]),
                start=str(item.get("start") or item["parent"]),
                tags=tuple(str(tag) for tag in item.get("tags", [])),
                expected_outcome=str(item.get("expected_outcome", "")),
                oracle_path=(
                    (source_dir / str(item["oracle"])).resolve()
                    if "oracle" in item else None
                ),
                commits=commits,
                review=review,
                update_existing=bool(item.get("update_existing", False)),
            )
        )

    scenario = Scenario(
        id=str(manifest["id"]),
        title=str(manifest["title"]),
        base_branch=str(manifest["base_branch"]),
        target_repo=str(manifest["target_repo"]),
        source_dir=source_dir.resolve(),
        cases=tuple(cases),
    )
    validate_scenario_files(scenario)
    return scenario


def validate_scenario_files(scenario: Scenario) -> None:
    base_dir = scenario.source_dir / "base"
    if not base_dir.is_dir():
        raise LabError(f"Missing base directory: {base_dir}")

    known_branches = {scenario.base_branch}
    for case in scenario.cases:
        if case.parent not in known_branches:
            raise LabError(
                f"Case '{case.id}' parent branch '{case.parent}' is not defined before the case"
            )
        if case.update_existing:
            if case.branch not in known_branches:
                raise LabError(
                    f"Case '{case.id}' updates unknown branch '{case.branch}'"
                )
        elif case.start not in known_branches:
            raise LabError(
                f"Case '{case.id}' start branch '{case.start}' is not defined before the case"
            )
        else:
            known_branches.add(case.branch)
        if case.review and case.oracle_path is None:
            raise LabError(f"Case '{case.id}' is reviewable but has no oracle")
        if case.review and case.oracle_path is not None and not case.oracle_path.is_file():
            raise LabError(f"Case '{case.id}' missing oracle: {case.oracle_path}")
        if case.review and case.oracle_path is not None:
            oracle = _load_json(case.oracle_path)
            if oracle.get("case_id") != case.id:
                raise LabError(f"{case.oracle_path} case_id does not match '{case.id}'")
            for group in ("expected_findings", "forbidden_findings"):
                for finding in oracle.get(group, []):
                    for pattern in finding.get("must_match", []):
                        re.compile(str(pattern), re.IGNORECASE | re.MULTILINE)

            expected_diff = oracle.get("expected_diff", {})
            for key in ("include_paths", "exclude_paths"):
                value = expected_diff.get(key, [])
                if not isinstance(value, list):
                    raise LabError(f"{case.oracle_path} expected_diff.{key} must be a list")

        for commit in case.commits:
            has_overlay = "overlay" in commit
            has_merge = "merge" in commit
            if has_overlay == has_merge:
                raise LabError(
                    f"Case '{case.id}' commit must define exactly one of overlay or merge"
                )
            if has_overlay:
                overlay_dir = scenario.source_dir / str(commit["overlay"])
                if not overlay_dir.is_dir():
                    raise LabError(f"Case '{case.id}' missing overlay directory: {overlay_dir}")
            if has_merge:
                source = str(commit["merge"])
                if source not in known_branches:
                    raise LabError(
                        f"Case '{case.id}' merge source '{source}' is not defined before the case"
                    )


def target_repo_path(scenario: Scenario, lab_root: Path = DEFAULT_LAB_ROOT) -> Path:
    return lab_root / "repos" / scenario.target_repo


def run_git(repo: Path, args: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise LabError(f"git {' '.join(args)} failed in {repo}: {detail}")
    return result


def _copy_file_without_source_mtime(src: str, dst: str) -> str:
    shutil.copyfile(src, dst)
    shutil.copymode(src, dst)
    now = time.time()
    os.utime(dst, (now, now))
    return dst


def _copy_tree_contents(src: Path, dest: Path) -> None:
    for child in src.iterdir():
        target = dest / child.name
        if child.is_dir():
            shutil.copytree(
                child,
                target,
                dirs_exist_ok=True,
                copy_function=_copy_file_without_source_mtime,
            )
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            _copy_file_without_source_mtime(str(child), str(target))


def _delete_paths(repo: Path, paths: Iterable[str]) -> None:
    for raw in paths:
        rel = Path(raw)
        if rel.is_absolute() or ".." in rel.parts:
            raise LabError(f"Refusing unsafe delete path: {raw}")
        path = repo / rel
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def _init_git_repo(repo: Path, base_branch: str) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    init = subprocess.run(
        ["git", "init", "-b", base_branch],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    if init.returncode != 0:
        fallback = subprocess.run(
            ["git", "init"],
            cwd=repo,
            text=True,
            capture_output=True,
            check=False,
        )
        if fallback.returncode != 0:
            detail = fallback.stderr.strip() or init.stderr.strip()
            raise LabError(f"git init failed in {repo}: {detail}")
        run_git(repo, ["checkout", "-B", base_branch])
    run_git(repo, ["config", "user.name", DEFAULT_USER_NAME])
    run_git(repo, ["config", "user.email", DEFAULT_USER_EMAIL])


def _commit_all(repo: Path, message: str) -> None:
    run_git(repo, ["add", "-A"])
    status = run_git(repo, ["status", "--porcelain"], check=True).stdout.strip()
    if not status:
        raise LabError(f"Commit '{message}' has no changes")
    run_git(repo, ["commit", "-m", message])


def _install_dev_links(repo: Path, workspace_root: Path = WORKSPACE_ROOT) -> None:
    exclude = repo / ".git" / "info" / "exclude"
    with exclude.open("a", encoding="utf-8") as fh:
        fh.write("\n# review_lab local links and outputs\n")
        fh.write("llm_auto_review\n.opencode\nartifacts/\n")

    links = {
        "llm_auto_review": workspace_root / "llm_auto_review",
        ".opencode": workspace_root / ".opencode",
    }
    for name, src in links.items():
        dst = repo / name
        if dst.exists() or dst.is_symlink() or not src.exists():
            continue
        try:
            dst.symlink_to(src, target_is_directory=src.is_dir())
        except OSError:
            # The absolute CLI path still works; links only make IDE commands convenient.
            continue


def build_scenario(
    scenario: Scenario,
    *,
    lab_root: Path = DEFAULT_LAB_ROOT,
    force: bool = False,
    workspace_root: Path = WORKSPACE_ROOT,
) -> Path:
    repo = target_repo_path(scenario, lab_root)
    if repo.exists():
        if not force:
            raise LabError(f"Target repo already exists: {repo} (use --force)")
        shutil.rmtree(repo)

    _init_git_repo(repo, scenario.base_branch)
    _copy_tree_contents(scenario.source_dir / "base", repo)
    _commit_all(repo, f"base: {scenario.id} review lab")

    for case in scenario.cases:
        if case.update_existing:
            run_git(repo, ["checkout", case.branch])
        else:
            run_git(repo, ["checkout", case.start])
            run_git(repo, ["checkout", "-b", case.branch])
        for commit in case.commits:
            if "merge" in commit:
                source = str(commit["merge"])
                message = str(commit.get("message") or f"merge {source}")
                run_git(repo, ["merge", "--no-ff", source, "-m", message])
                continue
            _delete_paths(repo, commit.get("delete", []))
            _copy_tree_contents(scenario.source_dir / str(commit["overlay"]), repo)
            _commit_all(repo, str(commit.get("message") or f"lab: {case.id}"))

    run_git(repo, ["checkout", scenario.base_branch])
    _install_dev_links(repo, workspace_root=workspace_root)
    return repo


def ensure_built(scenario: Scenario, lab_root: Path) -> Path:
    repo = target_repo_path(scenario, lab_root)
    if not (repo / ".git").is_dir():
        raise LabError(f"Target repo not built: {repo}. Run build first.")
    return repo


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def default_run_dir(repo: Path, scenario: Scenario, case: LabCase, mode: str) -> Path:
    safe_case = re.sub(r"[^A-Za-z0-9_]+", "_", case.id).strip("_")
    return repo / "artifacts" / f"review_lab_{scenario.id}_{safe_case}_{mode}_{_timestamp()}"


def prepare_case(
    scenario: Scenario,
    case_id: str,
    *,
    mode: str,
    lab_root: Path = DEFAULT_LAB_ROOT,
    run_dir: Optional[Path] = None,
    fast: bool = False,
    auto_base: bool = False,
    preset: str = "expect",
    workspace_root: Path = WORKSPACE_ROOT,
) -> Path:
    if mode != "single":
        raise LabError(f"Unsupported mode '{mode}'")
    case = scenario.case_by_id(case_id)
    if not case.review:
        raise LabError(f"Case '{case_id}' is setup-only and cannot be prepared")
    repo = ensure_built(scenario, lab_root)
    run_git(repo, ["checkout", case.branch])

    resolved_run_dir = (run_dir or default_run_dir(repo, scenario, case, mode)).resolve()
    script = workspace_root / "llm_auto_review" / "git_review_prompt.py"
    if not script.is_file():
        raise LabError(f"Missing review CLI: {script}")

    cmd = [sys.executable, str(script), "-p", preset]
    if not auto_base:
        cmd.extend(["--base", case.parent])
    if fast:
        cmd.extend(["--no-collect-context"])
    cmd.extend(["-o", str(resolved_run_dir)])

    result = subprocess.run(cmd, cwd=repo, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise LabError(f"prepare failed for {case.id} ({mode}): {detail}")
    _ensure_prepare_outputs(case, mode, resolved_run_dir, result)
    return resolved_run_dir


def _ensure_prepare_outputs(
    case: LabCase,
    mode: str,
    run_dir: Path,
    result: subprocess.CompletedProcess[str],
) -> None:
    required = (run_dir / "manifest.md",)
    missing = [str(path) for path in required if not path.is_file()]
    if not missing:
        return
    detail = result.stderr.strip() or result.stdout.strip() or "review CLI produced no diagnostic output"
    raise LabError(
        f"prepare for {case.id} ({mode}) did not create required outputs: "
        f"{', '.join(missing)}\n{detail}"
    )


def _candidate_output_text(run_dir: Path) -> str:
    parts: list[str] = []
    candidates = (
        run_dir / "judge" / "review_result.md",
        run_dir / "review_result.md",
        run_dir / "consolidated" / "findings.jsonl",
        run_dir / "logic" / "findings_logic.jsonl",
        run_dir / "architecture" / "findings_arch.jsonl",
    )
    for path in candidates:
        if path.is_file():
            parts.append(f"\n\n--- {path.relative_to(run_dir)} ---\n")
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "".join(parts)


def _matches_all(text: str, patterns: Sequence[str]) -> bool:
    return all(re.search(str(pattern), text, re.IGNORECASE | re.MULTILINE) for pattern in patterns)


def _raw_diff_paths(run_dir: Path) -> Optional[list[str]]:
    path = run_dir / "input" / "raw_diff.json"
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise LabError(f"Invalid raw_diff.json in {run_dir}: {exc}") from exc
        return [str(item.get("path", "")) for item in raw.get("files", []) if item.get("path")]

    prompt_path = run_dir / "04_diff.md"
    if not prompt_path.is_file():
        prompt_path = run_dir / "prompt.md"
    if not prompt_path.is_file():
        return None
    text = prompt_path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL)
    if not match:
        return None
    try:
        raw = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise LabError(f"Invalid structured diff JSON in {prompt_path}: {exc}") from exc
    return [str(item.get("path", "")) for item in raw.get("files", []) if item.get("path")]


def _evaluate_expected_diff(oracle: Mapping[str, Any], run_dir: Path) -> Mapping[str, Any]:
    expected = oracle.get("expected_diff") or {}
    include_paths = [str(path) for path in expected.get("include_paths", [])]
    exclude_paths = [str(path) for path in expected.get("exclude_paths", [])]
    if not include_paths and not exclude_paths:
        return {
            "diff_status": "not_checked",
            "diff_paths": [],
            "diff_missing_paths": [],
            "diff_forbidden_paths": [],
        }

    paths = _raw_diff_paths(run_dir)
    if paths is None:
        return {
            "diff_status": "no_raw_diff",
            "diff_paths": [],
            "diff_missing_paths": include_paths,
            "diff_forbidden_paths": [],
        }

    path_set = set(paths)
    missing = [path for path in include_paths if path not in path_set]
    forbidden = [path for path in exclude_paths if path in path_set]
    status = "pass" if not missing and not forbidden else "failed"
    return {
        "diff_status": status,
        "diff_paths": paths,
        "diff_missing_paths": missing,
        "diff_forbidden_paths": forbidden,
    }


def evaluate_case(
    scenario: Scenario,
    case_id: str,
    *,
    run_dir: Path,
) -> Mapping[str, Any]:
    case = scenario.case_by_id(case_id)
    if not case.review or case.oracle_path is None:
        raise LabError(f"Case '{case_id}' is setup-only and cannot be evaluated")
    oracle = _load_json(case.oracle_path)
    text = _candidate_output_text(run_dir)
    if not text.strip():
        text = ""

    matched_expected = []
    missing_expected = []
    for finding in oracle.get("expected_findings", []):
        item = {
            "id": finding.get("id"),
            "title": finding.get("title", ""),
            "must_match": finding.get("must_match", []),
        }
        if _matches_all(text, item["must_match"]):
            matched_expected.append(item)
        else:
            missing_expected.append(item)

    forbidden_present = []
    for finding in oracle.get("forbidden_findings", []):
        patterns = finding.get("must_match", [])
        if patterns and _matches_all(text, patterns):
            forbidden_present.append(
                {
                    "id": finding.get("id"),
                    "title": finding.get("title", ""),
                    "must_match": patterns,
                }
            )

    diff_result = _evaluate_expected_diff(oracle, run_dir)
    status = "pass"
    if diff_result["diff_status"] not in ("not_checked", "pass"):
        status = "diff_failed"
    elif missing_expected or forbidden_present:
        status = "review_needed"
    if status == "review_needed" and not text.strip() and oracle.get("expected_findings"):
        status = "no_output"

    result = {
        "scenario_id": scenario.id,
        "case_id": case.id,
        "branch": case.branch,
        "run_dir": str(run_dir),
        "status": status,
        "matched_expected": matched_expected,
        "missing_expected": missing_expected,
        "forbidden_present": forbidden_present,
        "oracle": str(case.oracle_path),
        **diff_result,
    }
    _write_evaluation(run_dir, result)
    return result


def _write_evaluation(run_dir: Path, result: Mapping[str, Any]) -> None:
    meta = run_dir / "meta"
    meta.mkdir(parents=True, exist_ok=True)
    (meta / "review_lab_evaluation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# Review Lab Evaluation",
        "",
        f"- Scenario: `{result['scenario_id']}`",
        f"- Case: `{result['case_id']}`",
        f"- Branch: `{result['branch']}`",
        f"- Status: `{result['status']}`",
        f"- Diff status: `{result['diff_status']}`",
        "",
        "## Matched Expected",
    ]
    for item in result["matched_expected"]:
        lines.append(f"- `{item['id']}` {item.get('title', '')}".rstrip())
    if not result["matched_expected"]:
        lines.append("- none")
    lines.extend(["", "## Missing Expected"])
    for item in result["missing_expected"]:
        lines.append(f"- `{item['id']}` {item.get('title', '')}".rstrip())
    if not result["missing_expected"]:
        lines.append("- none")
    lines.extend(["", "## Forbidden Present"])
    for item in result["forbidden_present"]:
        lines.append(f"- `{item['id']}` {item.get('title', '')}".rstrip())
    if not result["forbidden_present"]:
        lines.append("- none")
    lines.extend(["", "## Diff Check"])
    if result["diff_status"] == "not_checked":
        lines.append("- not checked")
    else:
        lines.append(f"- Paths: {len(result['diff_paths'])}")
        if result["diff_missing_paths"]:
            lines.append("- Missing expected paths:")
            for path in result["diff_missing_paths"]:
                lines.append(f"  - `{path}`")
        if result["diff_forbidden_paths"]:
            lines.append("- Forbidden paths present:")
            for path in result["diff_forbidden_paths"]:
                lines.append(f"  - `{path}`")
        if not result["diff_missing_paths"] and not result["diff_forbidden_paths"]:
            lines.append("- pass")
    (meta / "review_lab_evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def list_scenarios(scenarios_root: Path = SCENARIOS_ROOT) -> str:
    rows = []
    for manifest in sorted(scenarios_root.glob("*/scenario.json")):
        scenario = load_scenario(manifest.parent.name, scenarios_root=scenarios_root)
        rows.append(f"# {scenario.id}: {scenario.title}")
        for case in scenario.cases:
            if not case.review:
                continue
            tags = ",".join(case.tags) or "-"
            rows.append(
                f"{case.id}\t{case.branch}\tstart={case.start}\tparent={case.parent}\t"
                f"tags={tags}\t{case.expected_outcome}"
            )
    return "\n".join(rows)


def _parse_csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _select_cases(scenario: Scenario, tags: Sequence[str]) -> list[LabCase]:
    tag_set = set(tags)
    return [
        case
        for case in scenario.cases
        if case.review and (not tag_set or tag_set.intersection(case.tags))
    ]


def _normalize_base_policy(policy: str) -> str:
    value = policy.strip().lower()
    if value in {"explicit", "case", "parent"}:
        return "explicit"
    if value in {"auto", "auto-base", "autobase"}:
        return "auto"
    raise LabError(f"Unsupported base policy '{policy}'")


def _normalize_base_policies(policies: Sequence[str]) -> list[str]:
    result: list[str] = []
    for policy in policies:
        normalized = _normalize_base_policy(policy)
        if normalized not in result:
            result.append(normalized)
    if not result:
        raise LabError("At least one base policy is required")
    return result


def _validate_modes(modes: Sequence[str]) -> list[str]:
    result: list[str] = []
    for mode in modes:
        if mode != "single":
            raise LabError(f"Unsupported mode '{mode}'")
        if mode not in result:
            result.append(mode)
    if not result:
        raise LabError("At least one mode is required")
    return result


def _ensure_diagnose_repo(
    scenario: Scenario,
    *,
    lab_root: Path,
    force_build: bool,
) -> Path:
    repo = target_repo_path(scenario, lab_root)
    if force_build:
        return build_scenario(scenario, lab_root=lab_root, force=True)
    if (repo / ".git").is_dir():
        return repo
    if repo.exists():
        raise LabError(f"Target repo exists but is not a git repo: {repo} (use --force-build)")
    return build_scenario(scenario, lab_root=lab_root, force=False)


def run_diagnose(
    scenario: Scenario,
    *,
    modes: Sequence[str],
    tags: Sequence[str],
    base_policies: Sequence[str],
    lab_root: Path,
    fast: bool,
    force_build: bool,
    preset: str,
) -> Mapping[str, Any]:
    modes = _validate_modes(modes)
    policies = _normalize_base_policies(base_policies)
    selected = _select_cases(scenario, tags)
    repo = _ensure_diagnose_repo(scenario, lab_root=lab_root, force_build=force_build)
    run_root = repo / "artifacts" / f"review_lab_diagnose_{scenario.id}_{_timestamp()}"

    runs: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for case in selected:
        for policy in policies:
            for mode in modes:
                run_dir = run_root / policy / case.id / mode
                row: dict[str, Any] = {
                    "scenario_id": scenario.id,
                    "case_id": case.id,
                    "mode": mode,
                    "base_policy": policy,
                    "run_dir": str(run_dir.resolve()),
                    "deterministic_status": "pass",
                    "status": "prepared",
                    "diff_status": "not_checked",
                }
                try:
                    prepared = prepare_case(
                        scenario,
                        case.id,
                        mode=mode,
                        lab_root=lab_root,
                        run_dir=run_dir,
                        fast=fast,
                        auto_base=(policy == "auto"),
                        preset=preset,
                    )
                    row["run_dir"] = str(prepared)
                    evaluation = evaluate_case(scenario, case.id, run_dir=prepared)
                    row["status"] = evaluation["status"]
                    row["diff_status"] = evaluation["diff_status"]
                    if evaluation["diff_status"] not in ("pass", "not_checked"):
                        row["deterministic_status"] = "failed"
                        row["error"] = "diff check failed"
                except LabError as exc:
                    row["deterministic_status"] = "failed"
                    row["status"] = "prepare_failed"
                    row["error"] = str(exc)

                runs.append(row)
                if row["deterministic_status"] != "pass":
                    failures.append(row)

    return {
        "summary": {
            "scenario_id": scenario.id,
            "cases": len(selected),
            "runs": len(runs),
            "failures": len(failures),
            "modes": modes,
            "base_policies": policies,
            "lab_root": str(lab_root),
            "repo": str(repo),
        },
        "runs": runs,
        "failures": failures,
    }


def run_matrix(
    scenario: Scenario,
    *,
    modes: Sequence[str],
    tags: Sequence[str],
    lab_root: Path,
    fast: bool,
    auto_base: bool,
    preset: str,
) -> list[Mapping[str, str]]:
    selected = _select_cases(scenario, tags)
    runs: list[Mapping[str, str]] = []
    for case in selected:
        for mode in modes:
            run_dir = prepare_case(
                scenario,
                case.id,
                mode=mode,
                lab_root=lab_root,
                fast=fast,
                auto_base=auto_base,
                preset=preset,
            )
            runs.append({"case_id": case.id, "mode": mode, "run_dir": str(run_dir)})
    return runs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate git-branch review labs for llm_auto_review.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--lab-root", type=Path, default=DEFAULT_LAB_ROOT)
    parser.add_argument("--scenario", default="android_kotlin")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common_options(command: argparse.ArgumentParser) -> None:
        command.add_argument("--lab-root", type=Path, default=argparse.SUPPRESS)
        command.add_argument("--scenario", default=argparse.SUPPRESS)

    list_cmd = sub.add_parser("list")
    add_common_options(list_cmd)

    build = sub.add_parser("build")
    add_common_options(build)
    build.add_argument("--force", action="store_true")

    prepare = sub.add_parser("prepare")
    add_common_options(prepare)
    prepare.add_argument("--case", required=True)
    prepare.add_argument("--mode", choices=("single",), default="single")
    prepare.add_argument("--run-dir", type=Path)
    prepare.add_argument("--fast", action="store_true")
    prepare.add_argument("--auto-base", action="store_true")
    prepare.add_argument("--preset", default="expect")

    evaluate = sub.add_parser("evaluate")
    add_common_options(evaluate)
    evaluate.add_argument("--case", required=True)
    evaluate.add_argument("--run-dir", type=Path, required=True)

    matrix = sub.add_parser("matrix")
    add_common_options(matrix)
    matrix.add_argument("--modes", default="single")
    matrix.add_argument("--tags", default="")
    matrix.add_argument("--fast", action="store_true")
    matrix.add_argument("--auto-base", action="store_true")
    matrix.add_argument("--preset", default="expect")

    diagnose = sub.add_parser("diagnose")
    add_common_options(diagnose)
    diagnose.add_argument("--modes", default="single")
    diagnose.add_argument("--tags", default="")
    diagnose.add_argument("--base-policies", default="explicit,auto")
    diagnose.add_argument("--fast", action="store_true")
    diagnose.add_argument("--force-build", action="store_true")
    diagnose.add_argument("--preset", default="expect")
    diagnose.add_argument("--report", type=Path)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            print(list_scenarios())
            return 0

        scenario = load_scenario(args.scenario)
        lab_root = args.lab_root.resolve()

        if args.command == "build":
            repo = build_scenario(scenario, lab_root=lab_root, force=args.force)
            print(repo)
            return 0

        if args.command == "prepare":
            run_dir = prepare_case(
                scenario,
                args.case,
                mode=args.mode,
                lab_root=lab_root,
                run_dir=args.run_dir,
                fast=args.fast,
                auto_base=args.auto_base,
                preset=args.preset,
            )
            print(run_dir)
            return 0

        if args.command == "evaluate":
            result = evaluate_case(scenario, args.case, run_dir=args.run_dir.resolve())
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0

        if args.command == "matrix":
            modes = _parse_csv(args.modes)
            tags = _parse_csv(args.tags)
            runs = run_matrix(
                scenario,
                modes=modes,
                tags=tags,
                lab_root=lab_root,
                fast=args.fast,
                auto_base=args.auto_base,
                preset=args.preset,
            )
            print(json.dumps(runs, ensure_ascii=False, indent=2))
            return 0

        if args.command == "diagnose":
            result = run_diagnose(
                scenario,
                modes=_parse_csv(args.modes),
                tags=_parse_csv(args.tags),
                base_policies=_parse_csv(args.base_policies),
                lab_root=lab_root,
                fast=args.fast,
                force_build=args.force_build,
                preset=args.preset,
            )
            if args.report:
                report_path = args.report.resolve()
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )

            summary = result["summary"]
            print(
                "diagnose: "
                f"{summary['runs']} runs, {summary['failures']} failures, "
                f"scenario={summary['scenario_id']}, "
                f"modes={','.join(summary['modes'])}, "
                f"base_policies={','.join(summary['base_policies'])}"
            )
            if args.report:
                print(f"report: {args.report.resolve()}")
            for failure in result["failures"]:
                print(
                    "failure: "
                    f"{failure['case_id']} "
                    f"{failure['mode']} "
                    f"{failure['base_policy']} "
                    f"{failure.get('status')} "
                    f"{failure.get('diff_status')} "
                    f"{failure.get('error', '')}".rstrip(),
                    file=sys.stderr,
                )
            return 1 if result["failures"] else 0

        parser.error(f"unknown command {args.command}")
        return 2
    except LabError as exc:
        print(f"review_lab: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
