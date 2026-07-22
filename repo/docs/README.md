# Документация meta-репозитория `llm-review`

Каталог **не копируется** в целевой app-проект вместе с bundle.

## Разделение с runtime bundle

| Аудитория | Где |
|-----------|-----|
| Пользователи bundle в **своём git-проекте** | `python3 llm_auto_review/git_review_prompt.py --help`; расширенные материалы в [repo/target_docs/docs/](../target_docs/docs/) |
| Разработчики **инструмента** llm-review | `repo/docs/` (этот каталог), `repo/tests/`, `repo/TASKS/` |

## Содержание

| Файл | Тема |
|------|------|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Как вносить изменения, ветки, проверки |
| [TESTS.md](TESTS.md) | Архитектура `repo/tests/`, fixtures, команды |
| [MIGRATION.md](MIGRATION.md) | Завершённая миграция multi-agent, что удалено |
| [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md) | Решения диалога (исторический контекст) |
| [TASKS/INDEX.md](../TASKS/INDEX.md) | Бэклог задач (`/task` в meta-репо) |
| [IDEAS_PARKING.md](IDEAS_PARKING.md) | Парковка идей — не потерять отложенное (не в P1–P6) |

## Быстрые команды

```bash
python3 -m unittest discover -s repo/tests -p 'test_*.py' -v
python3 llm_auto_review/git_review_prompt.py --help
```
