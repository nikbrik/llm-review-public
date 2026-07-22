---
name: review-flow
description: "Multi-agent pipeline for structured code review: mapper → reviewers → prosecutor → defender → judge"
---

# Review Flow — Multi-Agent Code Review Pipeline

Этот скилл реализует пайплайн multi-agent code review, где каждый агент выполняет свою стадию и передаёт результат следующему.

---

## === ЖЁСТКИЕ ОГРАНИЧЕНИЯ (Constraint-First — читать перед всем остальным) ===

### ЗАПРЕЩЕНО: git и правки исходников продукта
- НЕ выполняй **никакие** git-команды: `diff`, `log`, `show`, `status`, `branch`, `rev-parse`, `merge-base`, **`cherry-pick`**, `merge`, `rebase`, `reset`, `revert`, `checkout`/`switch`, `stash`, `commit`, `add`, `push`, `pull`, `fetch`, …
- НЕ пытайся собрать diff вручную через execute_command/bash/grep.
- НЕ читай `.git/*` напрямую.
- НЕ пытайся заменить Setup шаг самостоятельным запуском git.
- НЕ изменяй исходники приложения (`src/`, `app/`, `lib/`, …). Пиши **только** в `artifacts/review_<ts>/` (outputs шагов, JSONL, `review_result.md`).

**Причина:** diff, meta и run directory собирает только CLI. Git или правки в продукте ломают контракт ревью и рискуют репозиторием.

### Setup через bash tool (OpenCode / Kilo)
- Setup — **одна** CLI-команда `git_review_prompt.py --step mapper` **с grep-контекстом** (флаг `--no-collect-context` **не** используй, если пользователь явно не попросил). `input/surrounding_context.md` — ключевая часть review-входа.
- **Timeout bash tool (обязательно):** при вызове bash/shell передай **`timeout` ≥ 300000** (5 мин), для больших KMP monorepo — **900000**. Setup на `[6/7]` собирает surrounding context через **batched grep** (CX1); дефолтный лимит OpenCode (~60–120 с) всё ещё может оборвать команду → **`Tool execution aborted`**, `input/raw_diff.json` **не создаётся**.
- **Критерий успеха setup:** `artifacts/review_<ts>/input/raw_diff.json` и `"setup": "done"` в `meta/step_status.json`. `surrounding_context.md` — когда в diff есть импортируемые типы (иначе CLI пишет «не создан»).
- **`Tool execution aborted`:** не переходи к `@mapper`. Повтори **ту же** setup-команду с **бóльшим `timeout`** у bash tool. **Не** «лечи» прерывание `--no-collect-context`.
- При огромном diff можно сузить диапазон (`-n`, `-c`, `--exclude`), но grep-контекст оставь включённым.
- Опционально для окружения: `OPENCODE_EXPERIMENTAL_BASH_DEFAULT_TIMEOUT_MS=900000` (см. user_guide).

### ЧТО ВМЕСТО GIT
- После успешного Setup читай `artifacts/review_<ts>/input/raw_diff.json` и `input/surrounding_context.md` (если создан). Если видишь путь `input/input`, это ошибка setup path — остановись и сообщи о ней.
- Если `raw_diff.json` нет — setup не выполнен. Сообщи об этом и остановись.

---

## Пайплайн

```
formatted diff + grep context
   ↓
[mapper] → mapper/units_detailed.jsonl, mapper/crosslinks.json, mapper/review_scope.md
   ↓
[logic_reviewer + architecture_reviewer] → logic/findings_logic.jsonl, architecture/findings_arch.jsonl
   ↓
[prosecutor] → prosecutor/prosecution_cases.jsonl
   ↓
[defender] → defender/defense_cases.jsonl
   ↓
[judge] → judge/review_result.md
```

## Структура артефактов

Каждый запуск пайплайна создаёт директорию `artifacts/review_<ts>/` (где `<ts>` — timestamp запуска):
```
artifacts/
  review_20250521_153000/
    input/
      raw_diff.json
      surrounding_context.md
    mapper/
      units_detailed.jsonl
      crosslinks.json
      review_scope.md
    logic/
      findings_logic.jsonl           <-- пишет logic_reviewer
    architecture/
      findings_arch.jsonl             <-- пишет architecture_reviewer
    prosecutor/
      prosecution_cases.jsonl         <-- пишет prosecutor
    defender/
      defense_cases.jsonl             <-- пишет defender
    judge/
      review_result.md                <-- пишет judge
    logs/
      mapper.log
      logic.log
      architecture.log
      prosecutor.log
      defender.log
      judge.log
    meta/
      run_config.json
      step_status.json
```

## Конфигурация пайплайна

Пайплайн состоит из следующих шагов в строгом порядке:

| Шаг | Агент | Зависимости | Вход | Выход |
|-----|-------|-------------|------|-------|
| 1 — Setup | review-flow (primary) | — | git diff | `input/raw_diff.json`, `input/surrounding_context.md` |
| 2 — Mapper | @mapper | Setup | `input/` | `mapper/units_detailed.jsonl`, `mapper/crosslinks.json`, `mapper/review_scope.md` |
| 3 — Logic Reviewer | @logic-reviewer | Mapper | `mapper/` | `logic/findings_logic.jsonl` |
| 4 — Architecture Reviewer | @architecture-reviewer | Mapper | `mapper/` | `architecture/findings_arch.jsonl` |
| 5 — Prosecutor | @prosecutor | Logic + Architecture reviewers | `logic/`, `architecture/` | `prosecutor/prosecution_cases.jsonl` |
| 6 — Defender | @defender | Prosecutor | `prosecutor/` | `defender/defense_cases.jsonl` |
| 7 — Judge | @judge | Defender | `mapper/`, `logic/`, `architecture/`, `prosecutor/`, `defender/` | `judge/review_result.md` |

**Примечание:** Шаги 3 (Logic Reviewer) и 4 (Architecture Reviewer) могут запускаться **параллельно**, так как:
- Не имеют общего состояния
- Пишут в разные выходные файлы
- Имеют независимые prompt-шаблоны

## Run directory

Каждый запуск создаёт `artifacts/review_<timestamp>/`:

```
artifacts/
  run_<ts>/
    input/
    mapper/
    logic/
    architecture/
    prosecutor/
    defender/
    judge/
    logs/
    meta/
```

### meta/run_config.json

```json
{
  "timestamp": "20250521_153000",
  "preset": "extreme",
  "mode": "single|multi",
  "git_base": "main",
  "steps": ["setup", "mapper", "logic", "architecture", "prosecutor", "defender", "judge"]
}
```

### meta/step_status.json

```json
{
  "setup": "done",
  "mapper": "done",
  "logic": "running",
  "architecture": "pending",
  "prosecutor": "pending",
  "defender": "pending",
  "judge": "pending"
}
```

Возможные статусы: `pending`, `running`, `done`, `failed`.

## Resume

При старте пайплайна:

1. Проверить наличие `artifacts/review_<latest>/meta/step_status.json`
2. Для каждого шага:
   - `done` — пропустить (уже выполнен)
   - `failed` — перезапустить
   - `pending` — выполнить в порядке очереди
   - `running` — считать упавшим, перезапустить
3. Записать `running` перед запуском шага
4. Записать `done` после успешного завершения
5. Записать `failed` + логи при ошибке

## Обработка ошибок

- Если шаг упал (non-zero exit, отсутствует output):
  1. Записать `"<step_name>": "failed"` в `meta/step_status.json`
  2. Записать stderr/stdout в `logs/<step_name>.log`
  3. Вывести сообщение об ошибке
  4. При фатальной ошибке: `exit 1`
- Если шаг завершился, но output-файл отсутствует — тоже считается ошибкой
- Resume: при следующем запуске шаг со статусом `failed` будет перезапущен

## Проверка output после каждого шага

После каждого шага проверять наличие ожидаемого output-файла:

| Шаг | Ожидаемый output |
|-----|-----------------|
| Setup | `input/raw_diff.json` |
| Mapper | `mapper/units_detailed.jsonl` |
| Logic Reviewer | `logic/findings_logic.jsonl` |
| Architecture Reviewer | `architecture/findings_arch.jsonl` |
| Prosecutor | `prosecutor/prosecution_cases.jsonl` |
| Defender | `defender/defense_cases.jsonl` |
| Judge | `judge/review_result.md` |

Если output отсутствует — шаг считается упавшим.

## Post-step gate и repair при schema errors

После записи артефактов шага выполни gate:

```bash
python3 llm_auto_review/git_review_prompt.py --finalize-step <step> -o artifacts/review_<ts>/
```

Если gate **не OK** (schema / missing files):

1. Не переходи к следующему шагу.
2. Один repair-pass: исправь **только** синтаксис/схему JSONL, не добавляй новых findings.
3. **JSONL/JSON — перезапись целиком:** прочитай файл, исправь строки по ошибкам gate, запиши **весь** файл заново. **Не** используй search-replace / patch edit (`oldString`/`newString`) — на JSONL он часто падает с «Could not find oldString» из‑за пробелов, экранирования и длины строк.
4. Вставь в prompt список ошибок из stderr gate.
5. Повтори `--finalize-step` для того же шага (максимум 2 repair-попытки).

**Когда вызывать repair:** после любого шага с JSONL (`mapper`, `logic`, `architecture`, `prosecutor`, `defender`, `consolidated`), если `--finalize-step` вернул schema-ошибки (пропущенное required-поле, лишние ключи, неверный `enum`). Исправляйте только синтаксис/схему по списку ошибок gate, без новых findings.

## Инструкции для primary-агента review-flow

1. **Setup:** bash tool с **`timeout` ≥ 300000** (KMP monorepo: 900000). Команда: `python3 llm_auto_review/git_review_prompt.py --step mapper --run-dir artifacts/review_<ts>/` (или `--mode multi` / `--mode light` с теми же `-n`/`-c`/`-o`). **Без** `--no-collect-context`. Готовит `input/raw_diff.json` и `input/surrounding_context.md`. Не передавай путь `input/input/` — `--run-dir` / `-o` = корень run.
2. **Mapper:** Запустить `@mapper` в контексте `artifacts/review_<ts>/`.
3. **Logic + Architecture reviewers:** Запустить `@logic-reviewer` и `@architecture-reviewer` (можно параллельно через Task tool).
3b. **Adversarial scope (по умолчанию selective):** после gate architecture CLI создаёт `meta/adversarial_scope.json`:
   ```bash
   python3 llm_auto_review/git_review_prompt.py --finalize-step architecture -o artifacts/review_<ts>/
   ```
   Проверь scope: только спорные `finding_id` идут в P/D. Пустой список → prosecutor/defender = `skipped`; judge всё равно по всем findings. Полный спор: `--adversarial full` при setup/finalize.
4. **Prosecutor:** Запустить `@prosecutor` (только id из scope; при `skipped` — не запускать).
5. **Defender:** Запустить `@defender`.
6. **Judge:** Запустить `@judge`. Итог — **`../review_<ts>.md`** в `artifacts/` (то же имя, что каталог run + `.md`); дубликат — `judge/review_result.md`.

Перед каждым шагом проверять `meta/step_status.json` для resume.
После каждого шага проверять наличие output-файла.

## Как запустить пайплайн

### Последовательный режим (по умолчанию)
```bash
# 1. Mapper — разбить diff на logical units
python3 llm_auto_review/git_review_prompt.py --step mapper -o artifacts/review_<ts>/
# В OpenCode: @mapper

# 2. Logic Reviewer — найти кандидатов в баги по логике
#    В OpenCode: @logic-reviewer

# 3. Architecture Reviewer — найти architectural findings
#    В OpenCode: @architecture-reviewer

# 4. Prosecutor — доказать, что каждый finding — это баг
#    В OpenCode: @prosecutor
#    Читает: logic/findings_logic.jsonl, architecture/findings_arch.jsonl
#    Пишет: prosecutor/prosecution_cases.jsonl

# 5. Defender — атаковать аргументы prosecutor, искать альтернативы
#    В OpenCode: @defender
#    Читает: prosecutor/prosecution_cases.jsonl
#    Пишет: defender/defense_cases.jsonl

# 6. Judge — вынести финальный вердикт
#    В OpenCode: @judge
#    Читает: mapper/units_detailed.jsonl, mapper/review_scope.md,
#            logic/findings_logic.jsonl, architecture/findings_arch.jsonl,
#            prosecutor/prosecution_cases.jsonl, defender/defense_cases.jsonl
#    Пишет: judge/review_result.md
#    Важно: не читает сырой diff — только через артефакты
```

### Параллельный режим (experimental)
```bash
# 1. Mapper (обязательно последовательно перед reviewers)
python3 llm_auto_review/git_review_prompt.py --step mapper -o artifacts/review_<ts>/
# В OpenCode: @mapper

# 2. Logic + Architecture reviewers — могут запускаться параллельно,
#    т.к. не имеют общего состояния и пишут в разные файлы
#    В OpenCode, используя Task tool:
#      task: @logic-reviewer && @architecture-reviewer

# 3. Prosecutor (последовательно после reviewers)

# 4. Defender (последовательно после prosecutor)

# 5. Judge (последовательно после defender)
```

Параллельность возможна благодаря:
- Отсутствию общего состояния между logic_reviewer и architecture_reviewer
- Разным выходным файлам (`logic/findings_logic.jsonl` vs `architecture/findings_arch.jsonl`)
- Независимым prompt-шаблонам

## Дополнительная информация

- Архитектура пайплайна: `multiagents_review_arch.md`
- Схема валидации units: `schemas/units_detailed.schema.json`
- Схема валидации findings: `schemas/findings.schema.json`
- Схема валидации cases: `schemas/cases.schema.json`
- Шаблон промпта mapper: `prompt_templates/agents/mapper.md`
- Шаблон промпта logic_reviewer: `prompt_templates/agents/logic_reviewer.md`
- Шаблон промпта architecture_reviewer: `prompt_templates/agents/architecture_reviewer.md`
- Шаблон промпта prosecutor: `prompt_templates/agents/prosecutor.md`
- Шаблон промпта defender: `prompt_templates/agents/defender.md`
- Шаблон промпта judge: `prompt_templates/agents/judge.md`
