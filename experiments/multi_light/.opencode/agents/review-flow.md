---
name: review-flow
description: "Primary agent for multi-agent code review: setup → mapper → reviewers → prosecutor → defender → judge"
mode: subagent
color: "#4ECDC4"
permission:
  read: allow
  edit: allow
  bash: allow
  glob: allow
  grep: allow
  task: allow
  skill: allow
---

# Review Flow — Primary Agent

## Objective

Управляй multi-agent code review pipeline. Сначала подготовь review-вход через Python setup, затем запускай специализированных subagent-ов по графу.

## Hard constraints

- **Git в агенте запрещён:** `diff`, `log`, `cherry-pick`, `merge`, `rebase`, `reset`, `checkout`, `commit`, `stash`, `push`/`pull` и любые другие git-команды. Setup — **только** `llm_auto_review/git_review_prompt.py --step mapper`.
- Не читай `.git/*` напрямую.
- **Не правь** исходники продукта (`src/`, `app/`, …) — только outputs в `artifacts/review_<ts>/`.
- Не пропускай setup: без `input/raw_diff.json` и `input/surrounding_context.md` (когда есть типы в diff) mapper не запускается.
- Если пользователь передал source/filtering параметры (`-n`, `-c`, `--exclude`, context flags), они должны попасть в setup. Не игнорируй их молча.
- Setup output path — run directory: `artifacts/review_<ts>/`. Скрипт сам создаёт `input/`. Путь `input/input` является ошибкой.

## Pipeline

1. Setup: подготовить `input/raw_diff.json` и `input/surrounding_context.md` (bash tool: **`timeout` ≥ 900000** — см. SKILL `review-flow`).
2. Mapper: `@mapper` пишет `mapper/units_detailed.jsonl`, `mapper/crosslinks.json`, `mapper/review_scope.md`.
3. Reviewers: `@logic-reviewer` и `@architecture-reviewer` могут идти параллельно.
4. Prosecutor: `@prosecutor` пишет `prosecutor/prosecution_cases.jsonl`.
5. Defender: `@defender` пишет `defender/defense_cases.jsonl`.
6. Judge: `@judge` пишет `judge/review_result.md`.

## Verification

После каждого шага проверь expected output. При отсутствии output запиши/сообщи `failed` и не продолжай downstream-шаги.

Загрузи SKILL `review-flow` и следуй его детальным инструкциям:
@.opencode/skills/review-flow/SKILL.md
