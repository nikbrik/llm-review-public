# Roadmap диалога — LLM Auto Review (2026-05)

Полная фиксация стратегического обсуждения, решений, причин и статуса реализации.  
Источник: серия сообщений владельца проекта и агента (Cloud Agent / Cursor), май 2026.  
Актуальный бэклог задач: [TASKS/INDEX.md](TASKS/INDEX.md). Краткая таблица: [TASKS/DECISIONS.md](TASKS/DECISIONS.md).

---

## Версия 1.2.0 (2026-05-22)

**Текущий релиз** — single intellect (S), канонические имена пресетов; см. [CHANGELOG.md](../CHANGELOG.md).

Тег git: `v1.2.0`. Активный бэклог: [TASKS/INDEX.md](TASKS/INDEX.md) (G2 deferred, L planned).

---

## Версия 1.1.0 (2026-05-22)

Multi intellect (P1–P6). Тег git: `v1.1.0`.

---

## Версия 1.0.0 (GA, 2026-05-22)

**Релиз 1.0** — первый GA; продукт готов к использованию в целевых git-проектах.

| Что входит в 1.0 | Где |
|------------------|-----|
| Single + multi + light | [user_guide.md](target_docs/docs/user_guide.md) |
| Truth tables, platform rules, gates, repair | ROADMAP §2.4–2.5, [CHANGELOG.md](../CHANGELOG.md) |
| Feedback v2, selective adversarial (default) | CHANGELOG 1.0.0 |
| IDE: OpenCode, Kilo, Roo, Cline | user_guide §6 |

Очередь `PRIORITY_*` для v1 **закрыта**. Новые фичи — ветка **1.x** (см. INDEX «Отложено / будущее»). Тег git: `v1.0.0` (исторический GA).

---

## 1. Контекст проекта

**LLM Auto Review** — переносимый bundle для подготовки LLM code review в git-репозиториях (в т.ч. Android/Kotlin, iOS).

| Слой | Путь | Роль |
|------|------|------|
| CLI / данные | `llm_auto_review/` | `git_review_prompt.py`, git utils, шаблоны, schemas |
| Single mode | `prompt_templates/prompt.md`, `extreme.md`, … | Один prompt — **основной** сценарий |
| Multi-agent | `.opencode/agents/`, `skills/review-flow/` | Mapper → logic ∥ arch → prosecutor → defender → judge |
| IDE-обёртки | `.opencode/`, `.roo/`, `.clinerules/`, `.kilocode/`, `.kilo/` | Команды и правила; multi — OpenCode/Kilo |
| Meta-репо | `repo/docs/`, `repo/tests/`, `repo/TASKS/` | Только в репозитории инструмента |

**Принцип, повторявшийся во всём диалоге:** Python готовит **данные** (diff, grep-контекст, gates); **оркестрация** multi — в OpenCode (локально), без дублирования в Python и **без CI/CD** в обозримом будущем.

---

## 2. Хронология диалога (суть по шагам)

### 2.1. Стартовый roadmap и приоритеты

Обсуждалась эволюция: CI-оркестратор, надёжность, «интеллект» (logic tables), platform/iOS, single vs multi, observability, tech-debt, экосистема Cursor.

**Реакция владельца:** не раздувать; локальная оркестрация через OpenCode **уже сделана**; CI/GitLab/`opencode serve` **не планируются**.

### 2.2. OpenCode vs Python-оркестратор

| Вариант | Решение | Почему |
|---------|---------|--------|
| Дублировать multi в `orchestrate_review.py` | **Отклонён** | Два источника правды, лишняя поддержка |
| Локальный OpenCode (agents + SKILL) | **Принят** | Уже работает; файловые артефакты, resume |
| CI с `opencode serve` | **Вне scope** | Явно: «не усложнять», «не в ближайшем будущем» |

### 2.3. Параллельность logic + architecture

Уточнение владельца: **уже параллельно** в OpenCode — не открытая задача.

### 2.4. Single vs multi vs light-multi

| Режим | Решение | Почему |
|-------|---------|--------|
| Single | Отдельный путь (`format_prompt`, пресеты) | Быстро, дёшево, ежедневное ревью |
| Multi «6 шагов» | Opt-in (`/review multi`) | Глубина, schema gates, тяжёлый PR |
| Multi «один агент вместо цепочки» | **Отклонён** | Теряется структура prosecutor/defender/judge |
| **Light-multi** (mapper + consolidated, 2 шага) | **Одобрено**, не реализовано | Баланс цена/качество между single и full multi |

### 2.5. PRIORITY E — intellect (logic tables, контекст, feedback)

**Одобрено целиком**, реализация **в очереди**:

- E.1: truth tables → prosecutor (ссылка на строку таблицы в обвинении)
- E.2: truth tables → judge (expectation → finding → verdict в `review_result.md`)
- E.3: контекст шире grep (callers/deps, spike в `llm_git_utils`)
- E.4: feedback loop по findings (accepted / false_positive / wontfix)

**Почему без смены архитектуры:** база уже в mapper/logic + `test_logic_tables.py`; усиление промптов и опциональный CLI, не новый оркестратор.

### 2.6. Platform rules (iOS / Android / overlay)

| Решение | Почему |
|---------|--------|
| **100% одобрено и реализовано** | Целевые проекты разные стеки; один фрагмент `platform_rules.md` + overlay `.llm-review/` |
| Kotlin/Android + iOS пресеты | `fragments/platforms/default.md`, `ios.md` |

### 2.7. Reliability multi

| Решение | Почему |
|---------|--------|
| **Делать (реализовано)** | Слабые модели ломают JSONL; нужны gates и repair |
| `--finalize-step`, repair в SKILL (max 2) | Локальная отладка без CI |

### 2.8. IDE: Cursor, Cline, Roo, Kilo

| IDE | Решение | Почему |
|-----|---------|--------|
| **Cursor** | **Оставить**: slash-команды и rules, без копии agents | Актуальное решение владельца; `.cursor/agents/` не возвращать |
| **Cline** | Rules + Workflows, **single only** | Multi нативно слабее; full multi → OpenCode/Kilo |
| **Roo** | **Оставить** (не удалять сейчас) | «Планы на будущее» — снятие отложено |
| **Kilo Code** | **Добавить** как остальные | Subagents, `.kilocode/commands/`, `.kilo/agent/` |
| OpenCode | Primary для multi | SKILL + Task tool |

### 2.9. Отложено / не делаем

| Тема | Статус | Причина |
|------|--------|---------|
| Global `~/bin` install | Не делаем | Портативность bundle важнее |
| Observability / tech-debt | Skip | Вне фокуса диалога |
| Multi-пресеты (`-p extreme` для multi) | Отложено | Overhead: профили по всем агентам + схемам |
| `migration_plan.md` | Удалён | Миграция завершена |
| `repo/docs/multiagent_migration/` | Удалён | Дублировал `user_guide`; см. [repo/docs/MIGRATION.md](docs/MIGRATION.md) |
| Python multi-orchestrator | Не делаем | OpenCode достаточен |

### 2.10. Консолидация PR (#16–#20 → #21)

Владелец: «странно пять PR» — всё слито в **один** draft PR [#21](https://github.com/nikbrik/llm-review/pull/21), ветка `cursor/consolidated-roadmap-1a59`. Старые PR (#16–#20) закрыть вручную как superseded.

### 2.11. Финализация агентов (последний блок до roadmap)

- Roo **не удалять**
- Kilo **добавить** по аналогии с OpenCode/Roo/Cline
- Часть задач сделана **без отложения** (platform, reliability, Cline, Kilo) — владелец согласился: «пусть будет так»

---

## 3. Матрица режимов и IDE (итог)

| Режим | CLI | OpenCode | Roo | Kilo | Cline |
|-------|-----|----------|-----|------|-------|
| Single | `git_review_prompt.py` | `/review` | `/review` | `/review-custom` | `/review.md` |
| Single extreme | `-p extreme` | `/review extreme` | preset arg | preset arg | preset в workflow |
| Multi full | `--mode multi` | `/review multi` | `MODE=multi` | `/review-custom multi` | — |
| Light multi | *план* | *план* | *план* | *план* | — |
| Tasks meta | — | `/task` | `/task` | `/task` | `/task.md` |

---

## 4. Что реализовано в ходе диалога

| ID | Содержание | Артефакты |
|----|------------|-----------|
| — | Удаление `migration_plan.md` | `repo/docs/` очищен позже целиком |
| E-doc | Спецификация intellect | `PRIORITY_E_*.md` |
| F | Cursor IDE entrypoints | `.cursor/commands/`, `.cursor/rules/`; без `.cursor/agents/` |
| G-doc | Спецификация light-multi | `PRIORITY_G_*.md` |
| H | Cline rules + workflows | `.clinerules/`; multi только OpenCode/Kilo |
| I | Platform rules | `platform_rules.py`, iOS/default, `.llm-review.example/` |
| J | Multi reliability | `--finalize-step`, repair в SKILL |
| K | Kilo Code | `.kilocode/`, `.kilo/` |
| — | DECISIONS, user_guide, README | CI вне scope, Roo оставлен |
| — | ROADMAP_DIALOGUE | этот файл |

**Тесты:** `python3 -m pytest repo/tests/ -v` — 207 passed, 1 skipped (на ветке consolidated).

---

## 5. Очередь задач (актуально 2026-05-22)

Очереди **E.1–E.4**, **G.1**, **P1–P6**, **I2/J2/E5/N/H2** — **реализованы**; файлы задач удалены. Сводка: [TASKS/INDEX.md](TASKS/INDEX.md), [CHANGELOG.md](../CHANGELOG.md).

| Задача | Статус |
|--------|--------|
| E.1–E.4, G.1, P1–P6 | **done** |
| G.2 Multi-пресеты | **deferred** → [PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md](TASKS/PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md) |
| L Roo deprecation | **planned** → [PRIORITY_L_ROO_DEPRECATION_01.md](TASKS/PRIORITY_L_ROO_DEPRECATION_01.md) |

Зонтичные спеки (reference): `PRIORITY_E_INTELLECT_*`, `PRIORITY_G_LIGHT_MULTI_*`, `PRIORITY_P_INTELLECT_*`.

---

## 6. Архитектурные инварианты (не нарушать)

1. Только **mapper** читает большой diff (`input/raw_diff.json`).
2. Обмен между агентами — **только файлы** в `artifacts/review_<ts>/`.
3. **Judge** — единственный пишет финальный `review_result.md` (full multi).
4. **Single mode** не подменяется multi «втихую».
5. **Нет CI/CD** оркестрации OpenCode в pipeline.
6. **Cursor** оставлять как commands/rules-only; не добавлять копию agents.
7. Схемы JSONL менять только с миграцией fixtures и `test_contract_alignment`.

---

## 7. Pull requests (история)

| PR | Ветка | Содержание | Статус |
|----|-------|------------|--------|
| #16 | `cursor/remove-migration-plan-1a59` | Удаление migration_plan | → superseded #21 |
| #17 | `cursor/intellect-review-approved-1a59` | PRIORITY E doc | → superseded #21 |
| #18 | `cursor/cursor-ide-support-1a59` | Cursor IDE support decision | → superseded #21 |
| #19 | `cursor/cline-rules-workflows-1a59` | Cline | → superseded #21 |
| #20 | `cursor/platform-rules-reliability-1a59` | Platform + reliability | → superseded #21 |
| **#21** | `cursor/consolidated-roadmap-1a59` | **Всё выше + Kilo + docs cleanup + roadmap** | **draft, merge target** |

---

## 8. Рассуждения «почему так» (сводка для будущих решений)

**Почему OpenCode, а не Python для multi?**  
Уже инвестированы agents, SKILL, resume, subagents через Task. Python остаётся для детерминированного setup и validation — разделение «данные vs поведение LLM».

**Почему не CI?**  
Владелец: локальная оркестрация достаточна; CI усложняет поддержку без плана на GitLab/Actions/`opencode serve`.

**Почему light-multi отдельно от full multi?**  
Full multi дорог; single не даёт units/crosslinks. Два шага — компромисс для «средних» PR.

**Почему Cline без multi workflow?**  
Extension не даёт тот же subagent graph; дублировать SKILL в Cline — ложная parity. Single в Cline, multi в OpenCode/Kilo.

**Почему Kilo двойная структура (`.kilocode/` + `.kilo/`)?**  
VS Code extension исторически использует `.kilocode/commands` и `.kilocode/rules`; новый CLI — `.kilo/agent`, `kilo.jsonc` (документация Kilo.ai).

**Почему удалили repo/docs?**  
Миграция завершена; актуальная правда — `user_guide.md` + SKILL; исторические 900+ строк создавали дрейф.

---

## 9. Команды проверки

```bash
python3 -m pytest repo/tests/ -v
python3 llm_auto_review/git_review_prompt.py --help
```

---

## 10. Связанные документы

- [repo/target_docs/docs/user_guide.md](target_docs/docs/user_guide.md)
- [repo/target_docs/docs/platform_rules.md](target_docs/docs/platform_rules.md)
- [.opencode/skills/review-flow/SKILL.md](../.opencode/skills/review-flow/SKILL.md)
- [repo/multiagents_review_arch.md](multiagents_review_arch.md) — исторический гайд (миграция завершена)

*Документ создан при финализации диалога. При новых решениях обновляйте этот файл и `TASKS/DECISIONS.md`.*
