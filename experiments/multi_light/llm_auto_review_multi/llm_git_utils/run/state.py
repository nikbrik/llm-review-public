"""Runtime state для review runs: layout, step_status, schema gates (single + multi/light)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence

PipelineMode = Literal["single", "multi", "light"]
RUN_CONFIG_FILENAME = "run_config.json"
META_DIR_NAME = "meta"


def build_cli_run_config_extra(
    args: Any,
    *,
    source: Optional[Any] = None,
    resolution: Optional[Any] = None,
) -> dict[str, Any]:
    """Сериализовать фактически применённые CLI-параметры для ``run_config.json``."""
    extra: dict[str, Any] = {}

    if getattr(args, "commit_hashes", None) is not None:
        extra["source_type"] = "hashes"
        extra["commit_hashes"] = list(args.commit_hashes)
    elif getattr(args, "commits", None) is not None:
        extra["source_type"] = "count"
        extra["commits_count"] = int(args.commits)
    else:
        extra["source_type"] = "fork"

    if source is not None and source.hashes:
        extra["resolved_commit_count"] = len(source.hashes)

    if resolution is not None:
        extra["git_base"] = resolution.base_branch
        extra["git_fork_point"] = resolution.fork_point
        extra["git_base_confidence"] = resolution.confidence
        extra["git_base_method"] = resolution.method
        extra["git_base_warnings"] = list(resolution.warnings)
        if resolution.hierarchy_policy is not None:
            extra["git_base_hierarchy_policy"] = resolution.hierarchy_policy
        if resolution.hierarchy_matched_pattern is not None:
            extra["git_base_hierarchy_matched_pattern"] = resolution.hierarchy_matched_pattern
        if resolution.hierarchy_candidates:
            extra["git_base_hierarchy_candidates"] = list(resolution.hierarchy_candidates)

    cli_base = getattr(args, "base", None)
    if cli_base is not None:
        extra["cli_base"] = cli_base
    cli_fork = getattr(args, "fork_point", None)
    if cli_fork is not None:
        extra["cli_fork_point"] = cli_fork

    platform = getattr(args, "_platform_resolution", None)
    if platform is not None:
        extra["platform_id"] = getattr(platform, "platform_id", None)
        extra["platform_source"] = getattr(platform, "source", None)
        extra["platform_reason"] = getattr(platform, "reason", None)

    mode = getattr(args, "mode", None)
    if mode is not None:
        extra["mode"] = mode
    step = getattr(args, "step", None)
    if step is not None:
        extra["step"] = step
    preset = getattr(args, "preset", None)
    if preset is not None:
        extra["preset"] = preset

    diff_format = getattr(args, "diff_format", None)
    if diff_format is not None:
        extra["diff_format"] = diff_format

    exclude = getattr(args, "exclude", None)
    extra["exclude"] = list(exclude) if exclude is not None else None
    extra["max_lines"] = getattr(args, "max_lines", None)
    extra["max_files"] = getattr(args, "max_files", None)
    extra["collect_context"] = getattr(args, "collect_context", None)
    if getattr(args, "context_deps", None) is not None:
        extra["context_deps"] = bool(args.context_deps)
    extra["max_context_files"] = getattr(args, "max_context_files", None)
    extra["max_context_lines"] = getattr(args, "max_context_lines", None)

    run_dir_arg = getattr(args, "run_dir", None)
    if run_dir_arg is not None:
        extra["cli_run_dir"] = str(run_dir_arg)
    input_dir_arg = getattr(args, "input_dir", None)
    if input_dir_arg is not None:
        extra["cli_input_dir"] = str(input_dir_arg)
    output = getattr(args, "output", None)
    if output is not None:
        extra["cli_output"] = str(output)

    inject_feedback = getattr(args, "inject_feedback", None)
    if inject_feedback is not None:
        extra["inject_feedback"] = bool(inject_feedback)

    adversarial = getattr(args, "adversarial", None)
    if adversarial is not None:
        extra["adversarial"] = adversarial
    min_sev = getattr(args, "adversarial_min_severity", None)
    if min_sev is not None:
        extra["adversarial_min_severity"] = min_sev

    return extra


def write_run_config(
    run_dir: Path,
    *,
    extra: Optional[dict[str, Any]] = None,
) -> Path:
    """Записать или обновить ``meta/run_config.json`` в run directory."""
    meta_dir = run_dir / META_DIR_NAME
    meta_dir.mkdir(parents=True, exist_ok=True)
    path = meta_dir / RUN_CONFIG_FILENAME

    payload: dict[str, Any] = {}
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            payload = {}

    if "timestamp" not in payload:
        payload["timestamp"] = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if extra:
        payload.update(extra)

    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path.resolve()

# --- Run layout: artifacts/review_<ts>/ (+ итог artifacts/review_<ts>.md) ---
SINGLE_REVIEW_ARTIFACTS_DIR = "review_artifacts"
SINGLE_REVIEW_RESULT_FILE = "review_result.md"
SINGLE_MANIFEST_FILE = "manifest.md"
REVIEW_DIR_STEM_RE = re.compile(r"^review_\d{8}_\d{6}$")
RUN_DIR_STEM_RE = re.compile(r"^run_\d{8}_\d{6}$")
ARTIFACTS_ROOT_NAME = "artifacts"
ARTIFACTS_PEER_RESULT_SUFFIX = ".md"
SINGLE_LAYOUT_DIRS: tuple[str, ...] = (META_DIR_NAME, SINGLE_REVIEW_ARTIFACTS_DIR)

FULL_STEP_ORDER: tuple[str, ...] = (
    "setup",
    "mapper",
    "logic",
    "architecture",
    "prosecutor",
    "defender",
    "judge",
)

LIGHT_STEP_ORDER: tuple[str, ...] = (
    "setup",
    "mapper",
    "consolidated",
)

# Обратная совместимость
STEP_ORDER: tuple[str, ...] = FULL_STEP_ORDER

ALL_STEP_NAMES: frozenset[str] = frozenset(FULL_STEP_ORDER) | frozenset(LIGHT_STEP_ORDER)

# Semantic gate применяется только к mapper/logic (см. run/semantic_gate.py).
SEMANTIC_GATE_STEPS: frozenset[str] = frozenset({"mapper", "logic"})

STEP_STATUSES: frozenset[str] = frozenset({"pending", "running", "done", "failed", "skipped"})

RUN_LAYOUT_DIRS: tuple[str, ...] = (
    "input",
    "mapper",
    "logic",
    "architecture",
    "prosecutor",
    "defender",
    "judge",
    "consolidated",
    "logs",
    "meta",
    "meta/prompts",
)


def step_order_for_mode(mode: str) -> tuple[str, ...]:
    """Шаги пайплайна для ``multi`` (full) или ``light``."""
    if mode == "light":
        return LIGHT_STEP_ORDER
    return FULL_STEP_ORDER

STEP_STATUS_FILENAME = "step_status.json"

# Относительные пути от run_dir → обязательные output-файлы шага.
STEP_REQUIRED_OUTPUTS: Dict[str, tuple[str, ...]] = {
    "setup": ("input/raw_diff.json",),
    "mapper": (
        "mapper/units_detailed.jsonl",
        "mapper/crosslinks.json",
        "mapper/review_scope.md",
    ),
    "logic": ("logic/findings_logic.jsonl",),
    "architecture": ("architecture/findings_arch.jsonl",),
    "prosecutor": ("prosecutor/prosecution_cases.jsonl",),
    "defender": ("defender/defense_cases.jsonl",),
    "judge": ("judge/review_result.md",),
    "consolidated": (
        "consolidated/findings.jsonl",
        "judge/review_result.md",
    ),
}

# (относительный путь, имя schema в schemas/)
STEP_SCHEMA_GATES: Dict[str, tuple[tuple[str, str], ...]] = {
    "mapper": (
        ("mapper/units_detailed.jsonl", "units_detailed.schema.json"),
        ("mapper/crosslinks.json", "crosslinks.schema.json"),
    ),
    "logic": (("logic/findings_logic.jsonl", "findings.schema.json"),),
    "architecture": (("architecture/findings_arch.jsonl", "findings.schema.json"),),
    "prosecutor": (("prosecutor/prosecution_cases.jsonl", "cases.schema.json"),),
    "defender": (("defender/defense_cases.jsonl", "cases.schema.json"),),
    "consolidated": (("consolidated/findings.jsonl", "findings.schema.json"),),
}


@dataclass
class GateResult:
    """Результат post-step gate (outputs + schema)."""

    step: str
    ok: bool
    errors: List[str] = field(default_factory=list)


def bundle_root() -> Path:
    """Корень переносимого каталога ``llm_auto_review/``."""
    return Path(__file__).resolve().parent.parent.parent


def project_root() -> Path:
    """Alias для ``bundle_root()`` (обратная совместимость)."""
    return bundle_root()


def schemas_dir() -> Path:
    return bundle_root() / "schemas"


def default_artifacts_root(cwd: Optional[Path] = None) -> Path:
    return (cwd or Path.cwd()) / ARTIFACTS_ROOT_NAME


def make_review_dir_name(timestamp: Optional[str] = None) -> str:
    ts = timestamp or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"review_{ts}"


def make_run_dir_name(timestamp: Optional[str] = None) -> str:
    """Alias ``make_review_dir_name`` (обратная совместимость API)."""
    return make_review_dir_name(timestamp)


def make_single_run_dir_name(timestamp: Optional[str] = None) -> str:
    return make_review_dir_name(timestamp)


def is_review_directory_name(name: str) -> bool:
    """``review_YYYYMMDD_HHMMSS`` — канонический stem (single / multi / light)."""
    return bool(REVIEW_DIR_STEM_RE.match(name))


def is_single_run_directory_name(name: str) -> bool:
    """Канонический ``review_<ts>``; для авто-детекта ``-o``."""
    return is_review_directory_name(name)


def is_run_directory_name(name: str) -> bool:
    """Прежний stem ``run_<ts>`` (нормализуется в ``review_<ts>``)."""
    return bool(RUN_DIR_STEM_RE.match(name))


def is_multi_run_directory_name(name: str) -> bool:
    return is_review_directory_name(name)


def normalize_run_directory_stem(stem: str) -> str:
    """``run_<ts>`` → ``review_<ts>``; иначе stem без изменений."""
    if RUN_DIR_STEM_RE.match(stem):
        return f"review_{stem[len('run_'):]}"
    return stem


def _is_canonical_run_stem(stem: str) -> bool:
    return is_review_directory_name(stem) or is_run_directory_name(stem)


def artifacts_peer_result_path(run_dir: Path) -> Path:
    """``artifacts/review_<ts>.md`` — итог рядом с каталогом ``artifacts/review_<ts>/``."""
    base = run_dir.expanduser()
    if not base.is_absolute():
        base = Path.cwd() / base
    base = base.absolute()
    if base.parent.name == ARTIFACTS_ROOT_NAME:
        return base.parent / f"{base.name}{ARTIFACTS_PEER_RESULT_SUFFIX}"
    return default_artifacts_root() / f"{base.name}{ARTIFACTS_PEER_RESULT_SUFFIX}"


def canonical_artifacts_run_path(path: Path, *, cwd: Optional[Path] = None) -> Path:
    """Перенести ``review_*`` / прежний ``run_*`` из корня cwd под ``artifacts/review_<ts>``.

    Явные пути уже внутри ``artifacts/`` и произвольные ``-o`` не меняются.
    ``run_<ts>`` нормализуется в ``review_<ts>`` (тот же timestamp).
    """
    base = (cwd or Path.cwd()).resolve()
    p = path.expanduser()
    if not p.is_absolute():
        p = (base / p).resolve()
    else:
        p = p.resolve()

    try:
        rel = p.relative_to(base)
    except ValueError:
        return p

    if not rel.parts:
        return p

    parts = list(rel.parts)
    if parts[0] == ARTIFACTS_ROOT_NAME:
        if len(parts) >= 2 and _is_canonical_run_stem(parts[1]):
            parts[1] = normalize_run_directory_stem(parts[1])
            return (base / Path(*parts)).resolve()
        return p

    first = parts[0]
    if first.endswith(".md"):
        stem = normalize_run_directory_stem(Path(first).stem)
        if _is_canonical_run_stem(Path(first).stem):
            target_name = stem + Path(first).suffix
            rest = parts[1:]
            target = base / ARTIFACTS_ROOT_NAME / target_name
            if rest:
                target = target.parent / Path(*rest)
            return target.resolve()
        return p

    if _is_canonical_run_stem(first):
        parts[0] = normalize_run_directory_stem(first)
        return (base / ARTIFACTS_ROOT_NAME / Path(*parts)).resolve()

    return p


def default_single_output_rel(*, split_phases: bool, timestamp: Optional[str] = None) -> str:
    """Относительный путь по умолчанию для single mode: ``artifacts/review_<ts>/``."""
    run_name = make_review_dir_name(timestamp)
    rel = f"artifacts/{run_name}"
    if split_phases:
        return f"{rel}/"
    return f"{rel}/prompt.md"


@dataclass(frozen=True)
class ReviewRunLayout:
    """Канонические пути run directory для single или multi/light."""

    root: Path
    meta_dir: Path
    artifacts_dir: Path
    result_path: Path
    peer_result_path: Path
    index_path: Path
    pipeline: PipelineMode

    @classmethod
    def for_single(cls, root: Path) -> ReviewRunLayout:
        base = root.resolve()
        return cls(
            root=base,
            meta_dir=base / META_DIR_NAME,
            artifacts_dir=base / SINGLE_REVIEW_ARTIFACTS_DIR,
            result_path=base / SINGLE_REVIEW_RESULT_FILE,
            peer_result_path=artifacts_peer_result_path(base),
            index_path=base / SINGLE_MANIFEST_FILE,
            pipeline="single",
        )

    @classmethod
    def for_multi(cls, root: Path, *, pipeline: PipelineMode = "multi") -> ReviewRunLayout:
        if pipeline not in ("multi", "light"):
            raise ValueError(f"Expected multi or light, got {pipeline!r}")
        base = root.resolve()
        return cls(
            root=base,
            meta_dir=base / META_DIR_NAME,
            artifacts_dir=base,
            result_path=base / "judge" / SINGLE_REVIEW_RESULT_FILE,
            peer_result_path=artifacts_peer_result_path(base),
            index_path=base / META_DIR_NAME / STEP_STATUS_FILENAME,
            pipeline=pipeline,
        )


def ensure_single_run_layout(run_dir: Path) -> None:
    """Создать ``meta/`` и ``review_artifacts/`` для single run."""
    base = run_dir.resolve()
    for name in SINGLE_LAYOUT_DIRS:
        (base / name).mkdir(parents=True, exist_ok=True)
    ensure_peer_result_stub(base)


def ensure_peer_result_stub(run_dir: Path) -> Path:
    """Создать пустой stub ``artifacts/review_<ts>.md``, если файла ещё нет."""
    path = artifacts_peer_result_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        path.write_text(
            f"# Review result\n\n"
            f"<!-- Запиши финальный отчёт сюда. Каталог run: `{run_dir.name}/` -->\n",
            encoding="utf-8",
        )
    return path.resolve()


def create_run_directory(
    artifacts_root: Optional[Path] = None,
    *,
    timestamp: Optional[str] = None,
    run_config_extra: Optional[dict[str, Any]] = None,
    pipeline_mode: str = "multi",
) -> Path:
    """Создать ``artifacts/review_<timestamp>/`` с полной структурой каталогов."""
    root = (artifacts_root or default_artifacts_root()).resolve()
    root.mkdir(parents=True, exist_ok=True)
    run_dir = root / make_review_dir_name(timestamp)
    run_dir.mkdir(parents=True, exist_ok=False)
    ensure_run_layout(run_dir)
    steps = step_order_for_mode(pipeline_mode)
    init_step_status(run_dir, steps=steps)
    extra: dict[str, Any] = {
        "mode": pipeline_mode,
        "pipeline": pipeline_mode,
        "steps": list(steps),
    }
    if run_config_extra:
        extra.update(run_config_extra)
    write_run_config(run_dir, extra=extra)
    ensure_peer_result_stub(run_dir)
    return run_dir.resolve()


def ensure_run_layout(run_dir: Path) -> None:
    """Создать поддиректории run directory, если их ещё нет."""
    base = run_dir.resolve()
    for name in RUN_LAYOUT_DIRS:
        (base / name).mkdir(parents=True, exist_ok=True)


def step_status_path(run_dir: Path) -> Path:
    return run_dir.resolve() / META_DIR_NAME / STEP_STATUS_FILENAME


def _steps_for_run(run_dir: Path) -> tuple[str, ...]:
    """Шаги из run_config или full по умолчанию."""
    config_path = run_dir.resolve() / META_DIR_NAME / "run_config.json"
    if config_path.is_file():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
            steps = data.get("steps")
            if isinstance(steps, list) and steps:
                return tuple(s for s in steps if s in ALL_STEP_NAMES)
            mode = data.get("mode", "multi")
            return step_order_for_mode(str(mode))
        except (json.JSONDecodeError, OSError):
            pass
    return FULL_STEP_ORDER


def init_step_status(run_dir: Path, *, steps: Optional[Sequence[str]] = None) -> Path:
    """Инициализировать все шаги в ``pending``."""
    order = tuple(steps) if steps is not None else _steps_for_run(run_dir)
    statuses = {step: "pending" for step in order}
    return write_step_status(run_dir, statuses)


def read_step_status(run_dir: Path) -> Dict[str, str]:
    order = _steps_for_run(run_dir)
    path = step_status_path(run_dir)
    if not path.exists():
        return {step: "pending" for step in order}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {step: "pending" for step in order}
    if not isinstance(data, dict):
        return {step: "pending" for step in order}
    result = {step: "pending" for step in order}
    for step in order:
        raw = data.get(step, "pending")
        if isinstance(raw, str) and raw in STEP_STATUSES:
            result[step] = raw
    return result


def write_step_status(run_dir: Path, statuses: Mapping[str, str]) -> Path:
    path = step_status_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = read_step_status(run_dir)
    for step, status in statuses.items():
        if step not in ALL_STEP_NAMES:
            continue
        if status not in STEP_STATUSES:
            raise ValueError(f"Invalid status {status!r} for step {step!r}")
        merged[step] = status
    path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path.resolve()


def set_step_status(run_dir: Path, step: str, status: str) -> Path:
    if step not in ALL_STEP_NAMES:
        raise KeyError(f"Unknown step: {step}")
    if status not in STEP_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    return write_step_status(run_dir, {step: status})


def check_required_outputs(run_dir: Path, step: str) -> List[str]:
    """Проверить наличие обязательных output-файлов шага."""
    errors: List[str] = []
    rel_paths = STEP_REQUIRED_OUTPUTS.get(step, ())
    base = run_dir.resolve()
    for rel in rel_paths:
        path = base / rel
        if not path.is_file():
            errors.append(f"missing required output: {rel}")
    return errors


def _normalize_cases_artifacts(run_dir: Path, step: str) -> None:
    """Привести prosecution/defense JSONL к cases.schema перед gate."""
    from llm_git_utils.run.cases_normalize import normalize_cases_jsonl_file

    base = run_dir.resolve()
    if step == "prosecutor":
        normalize_cases_jsonl_file(
            base / "prosecutor" / "prosecution_cases.jsonl",
            "prosecution",
        )
    elif step == "defender":
        normalize_cases_jsonl_file(
            base / "defender" / "defense_cases.jsonl",
            "defense",
        )


def _normalize_mapper_artifacts(run_dir: Path) -> None:
    """Привести units_detailed.jsonl к units_detailed.schema перед gate."""
    from llm_git_utils.run.units_normalize import normalize_units_jsonl_file

    normalize_units_jsonl_file(run_dir.resolve() / "mapper" / "units_detailed.jsonl")


def _normalize_findings_artifacts(run_dir: Path, step: str) -> None:
    """Привести findings_logic/arch JSONL к findings.schema перед gate."""
    from llm_git_utils.run.findings_normalize import normalize_findings_jsonl_file

    base = run_dir.resolve()
    if step == "logic":
        normalize_findings_jsonl_file(
            base / "logic" / "findings_logic.jsonl",
            default_agent="logic_reviewer",
        )
    elif step == "architecture":
        normalize_findings_jsonl_file(
            base / "architecture" / "findings_arch.jsonl",
            default_agent="architecture_reviewer",
        )
    elif step == "consolidated":
        normalize_findings_jsonl_file(
            base / "consolidated" / "findings.jsonl",
            default_agent="consolidated_reviewer",
        )


def validate_step_schemas(run_dir: Path, step: str) -> List[str]:
    """Валидировать JSON/JSONL артефакты шага по JSON Schema."""
    from prompt_templates.validators import validate_json_object, validate_jsonl

    if step == "mapper":
        _normalize_mapper_artifacts(run_dir)
    if step in ("logic", "architecture", "consolidated"):
        _normalize_findings_artifacts(run_dir, step)
    if step in ("prosecutor", "defender"):
        _normalize_cases_artifacts(run_dir, step)

    errors: List[str] = []
    base = run_dir.resolve()
    schema_root = schemas_dir()

    for rel_path, schema_name in STEP_SCHEMA_GATES.get(step, ()):
        artifact = base / rel_path
        schema_path = schema_root / schema_name
        if not artifact.is_file():
            continue
        if not schema_path.is_file():
            errors.append(f"schema not found: {schema_name}")
            continue
        if rel_path.endswith(".jsonl"):
            results = validate_jsonl(artifact, schema_path)
            for r in results:
                errors.append(f"{rel_path} line {r.line}: {r.message}")
        else:
            try:
                data = json.loads(artifact.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"{rel_path}: JSON parse error: {exc.msg}")
                continue
            if not isinstance(data, dict):
                errors.append(f"{rel_path}: expected JSON object")
                continue
            for msg in validate_json_object(data, schema_path):
                errors.append(f"{rel_path}: {msg}")
    return errors


def format_gate_errors_for_display(
    errors: List[str],
    *,
    limit: int = 24,
) -> List[str]:
    """Сжать длинный список однотипных schema-ошибок для CLI (UI обрезает вывод)."""
    if len(errors) <= limit:
        return errors

    units = [e for e in errors if "units_detailed.jsonl" in e]
    rest = [e for e in errors if "units_detailed.jsonl" not in e]
    if not units:
        return errors[:limit] + [f"... and {len(errors) - limit} more"]

    line_nums = sorted(
        {
            m.group(1)
            for e in units
            for m in [re.search(r"line (\d+):", e)]
            if m
        },
        key=int,
    )
    header = (
        f"mapper/units_detailed.jsonl: {len(units)} schema error(s) "
        f"on {len(line_nums)} JSONL line(s)"
    )
    if line_nums:
        per_line = max(1, len(units) // max(1, len(line_nums)))
        header += f" (~{per_line} per line; diff-shaped rows ≈14 each)"
    header += " — re-run --finalize-step mapper after units_normalize fix"
    sample = units[:10]
    out = [header, *sample]
    if len(units) > len(sample):
        out.append(f"... suppressed {len(units) - len(sample)} units_detailed message(s)")
    return out + rest


def gate_step(
    run_dir: Path,
    step: str,
    *,
    validate_schema: bool = True,
    validate_semantic: bool = True,
) -> GateResult:
    """Post-step gate: обязательные файлы + schema + semantic (mapper/logic)."""
    if step not in ALL_STEP_NAMES:
        return GateResult(step=step, ok=False, errors=[f"unknown step: {step}"])

    errors = check_required_outputs(run_dir, step)
    if validate_schema and not errors:
        errors.extend(validate_step_schemas(run_dir, step))

    if validate_semantic and not errors and step in SEMANTIC_GATE_STEPS:
        try:
            from llm_git_utils.run.semantic_gate import validate_step_semantics
        except ModuleNotFoundError:
            errors.append(
                "llm_git_utils.run.semantic_gate отсутствует — обновите bundle "
                "llm_auto_review/ (файл llm_git_utils/run/semantic_gate.py) "
                "или отключите проверку: --no-semantic-gate",
            )
        else:
            errors.extend(validate_step_semantics(run_dir, step))

    if step in ("judge", "consolidated") and not errors:
        from prompt_templates.validators import validate_review_result_markdown

        rr_path = run_dir.resolve() / "judge" / "review_result.md"
        if rr_path.is_file():
            md_errors = validate_review_result_markdown(
                rr_path.read_text(encoding="utf-8"),
            )
            for msg in md_errors:
                errors.append(f"judge/review_result.md: {msg}")

    return GateResult(step=step, ok=len(errors) == 0, errors=errors)


def finalize_step(
    run_dir: Path,
    step: str,
    *,
    validate_schema: bool = True,
    validate_semantic: bool = True,
) -> GateResult:
    """Проверить gate и выставить ``done`` или ``failed``."""
    result = gate_step(
        run_dir,
        step,
        validate_schema=validate_schema,
        validate_semantic=validate_semantic,
    )
    set_step_status(run_dir, step, "done" if result.ok else "failed")
    return result


def resume_next_step(run_dir: Path) -> Optional[str]:
    """Первый шаг для resume: ``failed`` или ``pending`` (``running`` → retry)."""
    statuses = read_step_status(run_dir)
    for step in _steps_for_run(run_dir):
        st = statuses.get(step, "pending")
        if st in ("failed", "pending", "running"):
            return step
    return None


def is_pipeline_complete(run_dir: Path) -> bool:
    statuses = read_step_status(run_dir)
    return all(statuses.get(s) == "done" for s in _steps_for_run(run_dir))
