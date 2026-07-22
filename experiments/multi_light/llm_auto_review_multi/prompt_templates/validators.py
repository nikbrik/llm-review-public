"""Валидация JSONL по JSON Schema и структуры ``review_result.md``.

Использование:
    from prompt_templates.validators import validate_jsonl, validate_review_result_markdown

    errors = validate_jsonl("path/to/data.jsonl", "schemas/units_detailed.schema.json")
    if errors:
        for e in errors:
            print(f"Строка {e.line}: {e.message}")
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

CANONICAL_REVIEW_RESULT_HEADINGS: List[str] = [
    "## Обзор изменений",
    "## Ожидания после изменений",
    "## Внутренний спор по кандидатам",
    "## Найденные баги и проблемы",
    "## Резюме",
    "## ПОДОЗРЕНИЯ",
]

JUDGE_CANONICAL_INPUT_PATHS: List[str] = [
    "mapper/units_detailed.jsonl",
    "mapper/review_scope.md",
    "logic/findings_logic.jsonl",
    "architecture/findings_arch.jsonl",
    "prosecutor/prosecution_cases.jsonl",
    "defender/defense_cases.jsonl",
]

try:
    from jsonschema import ValidationError as _JSValidationError
    from jsonschema import validate as _jsonschema_validate

    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


@dataclass
class ValidationResult:
    """Результат валидации одной строки JSONL."""

    line: int
    message: str
    item: Optional[dict] = None


def _check_required(item: dict, required: List[str]) -> List[str]:
    """Проверяет наличие required полей."""
    errors: List[str] = []
    for field in required:
        if field not in item or item[field] is None:
            errors.append(f"'required' field '{field}' is missing")
    return errors


def _check_types(item: dict, properties: dict) -> List[str]:
    """Проверяет типы полей."""
    errors: List[str] = []
    for field, field_schema in properties.items():
        if field not in item:
            continue
        value = item[field]
        if value is None:
            continue
        expected_type = field_schema.get("type")

        if expected_type == "array":
            if not isinstance(value, list):
                errors.append(f"'{field}': expected array, got {type(value).__name__}")
            else:
                items_schema = field_schema.get("items", {})
                if items_schema.get("type") == "string":
                    for i, v in enumerate(value):
                        if not isinstance(v, str):
                            errors.append(
                                f"'{field}[{i}]': expected string, got {type(v).__name__}"
                            )
        elif expected_type == "string" and not isinstance(value, str):
            errors.append(f"'{field}': expected string, got {type(value).__name__}")
        elif expected_type == "string" and isinstance(value, str):
            pattern = field_schema.get("pattern")
            if pattern and not re.fullmatch(pattern, value):
                errors.append(
                    f"'{field}': value '{value}' does not match pattern {pattern!r}",
                )
        elif expected_type == "object" and not isinstance(value, dict):
            errors.append(f"'{field}': expected object, got {type(value).__name__}")

        # Enum check
        enum_values = field_schema.get("enum")
        if enum_values is not None and value not in enum_values:
            errors.append(
                f"'{field}': value '{value}' not in enum {enum_values}"
            )
    return errors


def _check_if_then_else(item: dict, schema: dict) -> List[str]:
    """Проверяет allOf с if/then/else блоками.

    Поддерживается:
      {"allOf": [{"if": {...}, "then": {...}}, {"if": {...}, "then": {...}}]}
    Каждый блок if/then работает как: если if совпадает — проверь then.
    """
    errors: List[str] = []
    all_of = schema.get("allOf", [])
    if not all_of:
        return errors

    for block in all_of:
        if_block = block.get("if", {})
        then_block = block.get("then")

        if not then_block:
            continue

        # Проверяем, удовлетворяет ли item условию if
        if_properties = if_block.get("properties", {})
        if_required = if_block.get("required", [])

        # Сначала проверяем required условия if
        if_errs = _check_required(item, if_required)
        if if_errs:
            continue  # условие if не выполнено — then не применяем

        # Проверяем значения в if
        if_matches = True
        for field, cond in if_properties.items():
            if field not in item:
                if_matches = False
                break
            cond_val = cond.get("const")
            if cond_val is not None and item[field] != cond_val:
                if_matches = False
                break

        if if_matches:
            # Условие выполнено — проверяем then
            then_required = then_block.get("required", [])
            errors.extend(_check_required(item, then_required))

    return errors


def _validate_with_fallback(item: dict, schema: dict) -> List[str]:
    """Упрощённая валидация без jsonschema.

    Покрывает: required, типы полей, enum, allOf/if/then/else, additionalProperties.
    """
    errors: List[str] = []

    # Required fields
    required = schema.get("required", [])
    errors.extend(_check_required(item, required))

    # Type checks
    properties = schema.get("properties", {})
    errors.extend(_check_types(item, properties))

    # allOf with if/then/else
    errors.extend(_check_if_then_else(item, schema))

    # Additional properties
    additional = schema.get("additionalProperties")
    if additional is False:
        allowed = set(properties.keys())
        for key in item:
            if key not in allowed:
                errors.append(f"'{key}': unexpected field (additionalProperties: false)")
    elif isinstance(additional, dict):
        ap_type = additional.get("type")
        item_schema = additional.get("items") if ap_type == "array" else None
        for key, value in item.items():
            if key in properties:
                continue
            if ap_type == "array":
                if not isinstance(value, list):
                    errors.append(
                        f"'{key}': expected array, got {type(value).__name__}",
                    )
                    continue
                if isinstance(item_schema, dict) and item_schema.get("type") == "string":
                    pattern = item_schema.get("pattern")
                    for i, element in enumerate(value):
                        if not isinstance(element, str):
                            errors.append(
                                f"'{key}[{i}]': expected string, got {type(element).__name__}",
                            )
                        elif pattern and not re.fullmatch(pattern, element):
                            errors.append(
                                f"'{key}[{i}]': value '{element}' does not match pattern {pattern!r}",
                            )

    return errors


def validate_json_object(
    data: dict,
    schema_path: str | Path,
) -> List[str]:
    """Валидирует один JSON-объект по JSON Schema.

    Returns:
        Список сообщений об ошибках. Пустой список — всё ок.
    """
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))

    if HAS_JSONSCHEMA:
        try:
            _jsonschema_validate(instance=data, schema=schema)
            return []
        except _JSValidationError as exc:
            return [exc.message]

    return _validate_with_fallback(data, schema)


def validate_jsonl(
    jsonl_path: str | Path,
    schema_path: str | Path,
    *,
    skip_empty_lines: bool = True,
) -> List[ValidationResult]:
    """Валидирует JSONL-файл по JSON Schema.

    Args:
        jsonl_path: Путь к JSONL-файлу.
        schema_path: Путь к JSON Schema-файлу.
        skip_empty_lines: Пропускать пустые строки (не валидировать).

    Returns:
        Список ошибок валидации. Пустой список — всё ок.
    """
    errors: List[ValidationResult] = []

    # Загружаем схему
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))

    lines = Path(jsonl_path).read_text(encoding="utf-8").splitlines()

    for i, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()

        if skip_empty_lines and not stripped:
            continue

        try:
            item: Any = json.loads(stripped)
        except json.JSONDecodeError as exc:
            errors.append(
                ValidationResult(
                    line=i,
                    message=f"JSON parse error: {exc.msg}",
                    item=None,
                )
            )
            continue

        if not isinstance(item, dict):
            errors.append(
                ValidationResult(
                    line=i,
                    message=f"Expected JSON object, got {type(item).__name__}",
                    item=None,
                )
            )
            continue

        if HAS_JSONSCHEMA:
            try:
                _jsonschema_validate(instance=item, schema=schema)
            except _JSValidationError as exc:
                errors.append(
                    ValidationResult(
                        line=i,
                        message=exc.message,
                        item=item,
                    )
                )
        else:
            field_errors = _validate_with_fallback(item, schema)
            for msg in field_errors:
                errors.append(
                    ValidationResult(
                        line=i,
                        message=msg,
                        item=item,
                    )
                )

    return errors


def validate_review_result_markdown(text: str) -> List[str]:
    """Проверить структуру финального ``review_result.md``.

    Returns:
        Список сообщений об ошибках. Пустой список — структура ок.
    """
    errors: List[str] = []

    positions = [text.find(h) for h in CANONICAL_REVIEW_RESULT_HEADINGS]
    for heading, pos in zip(CANONICAL_REVIEW_RESULT_HEADINGS, positions):
        if pos < 0:
            errors.append(f"missing required heading: {heading}")

    if not errors and positions != sorted(positions):
        errors.append("headings are not in canonical order")

    bugs_start = text.find("## Найденные баги и проблемы")
    resume_start = text.find("## Резюме")
    if bugs_start >= 0 and resume_start > bugs_start:
        bugs_section = text[bugs_start:resume_start]
        if re.search(r"\[ОТВЕРГНУТО\]", bugs_section):
            errors.append(
                "[ОТВЕРГНУТО] must not appear in '## Найденные баги и проблемы'",
            )

    dispute_start = text.find("## Внутренний спор по кандидатам")
    if dispute_start >= 0 and bugs_start > dispute_start:
        dispute_section = text[dispute_start:bugs_start]
        if re.search(r"\[ПОДТВЕРЖДЕНО\]", dispute_section):
            errors.append(
                "[ПОДТВЕРЖДЕНО] should not appear in dispute section "
                "(only in '## Найденные баги и проблемы')",
            )

    return errors
