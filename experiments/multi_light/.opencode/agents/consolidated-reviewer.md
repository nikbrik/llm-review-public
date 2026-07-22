---
name: consolidated-reviewer
description: "Light multi: один проход logic+arch+финальный review_result.md"
mode: subagent
color: "#16A085"
permission:
  read: allow
  edit: allow
  bash: allow
  glob: allow
  grep: allow
  task: deny
  skill: deny
---

# Consolidated reviewer wrapper

## IO contract
Читай `mapper/units_detailed.jsonl`, `mapper/review_scope.md`, `mapper/crosslinks.json`, опционально `input/surrounding_context.md` и `input/context_dependencies.md`.

Пиши:
- `consolidated/findings.jsonl`
- `judge/review_result.md`

## Rules
- Не читай `input/raw_diff.json`.
- Не запускай git.
- Только light-multi профиль (после mapper).

Используй инструкции из шаблона:
@llm_auto_review/prompt_templates/agents/consolidated_reviewer.md
