# Миграция и история архитектуры

## Текущее состояние (2026-05)

Миграция на **structured multi-agent review** завершена. Единая точка входа для пользователей — `python3 llm_auto_review/git_review_prompt.py --help`; расширенный гайд — [user_guide.md](../target_docs/docs/user_guide.md).

| Было (ранее) | Сейчас |
|---------------|--------|
| Один большой prompt без JSONL | `artifacts/review_<ts>/` + шаги mapper → … → judge |
| Русские маркеры в machine-readable diff | `input/raw_diff.json` (English enums) |
| `migration_plan.md` | **Удалён** |
| `repo/docs/multiagent_migration/` | **Удалён** (дублировал user_guide) |
| Python multi-orchestrator | **Не планируется** — OpenCode / Kilo SKILL `review-flow` |

## Режимы после миграции

| Режим | CLI | Статус |
|-------|-----|--------|
| Single | `git_review_prompt.py` | Основной сценарий |
| Multi full | `--mode multi` | 6+ агентов, schema gates |
| Light | `--mode light` | mapper + consolidated |

## Single-пресеты (1.2+)

Имена single-пресетов берутся из top-level файлов `llm_auto_review/prompt_templates/*.md` (см. [single_mode_presets.md](../target_docs/docs/single_mode_presets.md)).

Исторические имена и текущие файлы:

| Было | Файл шаблона | Близкий аналог |
|------|-------------|----------------|
| `extreme` | `extreme.md` | `deep.md` |
| *(снято)* `arch1_1`, `expectations`, `expectation` | `semantic.md` (`-p semantic`) | `expect.md` |
| *(снято)* `arch1_2` | `attack.md` (`-p attack`) | `debate.md` |

**Сняты:** `arch1_*`, `expectation`, `expectations`, `adversarial` — используйте имя существующего файла preset.
`-p extreme` снова загружает **`extreme.md`**, не `deep`.

## Что не переносится в app-репо

При копировании bundle в целевой проект **не копируйте** `repo/` — только `llm_auto_review/` и IDE-каталоги (см. [корневой README](../../README.md)).

## Roadmap и отложенное

- Multi-пресеты (`-p extreme` для всего multi) — deferred, см. `repo/TASKS/PRIORITY_G2_*`
- Roo deprecation — planned, не сейчас

Подробные решения: [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md).
