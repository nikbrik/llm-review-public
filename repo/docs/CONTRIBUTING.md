# Contributing — llm-review (meta-репозиторий)

## Что куда класть

| Изменение | Каталог |
|-----------|---------|
| CLI, grep, gates, schemas | `llm_auto_review/` |
| Тесты, fixtures | `repo/tests/` |
| Пользовательская документация | `repo/target_docs/docs/` |
| Roadmap, задачи, dev-notes | `repo/docs/`, `repo/TASKS/`, `ROADMAP_DIALOGUE.md` |
| Идеи вне очереди (icebox) | [IDEAS_PARKING.md](IDEAS_PARKING.md) |
| IDE slash-команды | `.opencode/`, `.kilocode/`, `.kilo/`, `.clinerules/`, `.roo/` |
| Пример `.llm-review/` для app-репо | `.llm-review.example/` |

**Не коммитить:** `artifacts/` (каталоги `artifacts/review_*`), сгенерированные `review_prompt_*` в корне (см. корневой `.gitignore`).

## Ветки и PR

- Feature: `cursor/<описание>-9d8e` (cloud agent) или обычные имена для локальной разработки.
- Base: `main`.
- Перед PR: [TESTS.md](TESTS.md).

## Протокол задач `/task`

Только если в корне есть `repo/TASKS/INDEX.md` (этот репозиторий).  
Бэклог реализации закрыт; новые задачи — `repo/TASKS/PRIORITY_<X>_<NAME>_<NN>.md` + строка в `INDEX.md`.

## Документация

- Правка user-facing текста → `repo/target_docs/docs/`. Эти файлы не входят в prod runtime bundle; в app-репо копируется только `llm_auto_review/`.
- Правка тестов/fixtures → обновить [TESTS.md](TESTS.md) при смене layout.

## Контакты и решения

Архитектурные инварианты: [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md).  
Отложенные идеи (не в INDEX): [IDEAS_PARKING.md](IDEAS_PARKING.md).
