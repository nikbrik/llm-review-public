---
description: "LLM Auto Review — обзор проекта и режимов"
alwaysApply: true
---

# LLM Auto Review

Инструмент готовит **review-вход из git** для single review через агента.
В этом meta-репозитории также есть dev-workflow для задач:

| Режим | Когда | Команда |
|-------|--------|---------|
| **Single** | Обычное ревью текущей ветки через auto-base | `/review.md` |
| **Tasks** | Разработка задач из `repo/TASKS/` | `/task.md` |

- CLI: `python3 llm_auto_review/git_review_prompt.py`
- Справка CLI: `python3 llm_auto_review/git_review_prompt.py --help`; пресеты: `llm_auto_review/prompt_templates/*.md`
- Промпты single review: `llm_auto_review/prompt_templates/`

## Default `/review` UX

Обычный пользователь запускает `/review` без аргументов. Cline **не должен спрашивать**, какую ветку или коммиты ревьюить; preset выбирается отдельным вопросом с помощью инструмента `question`, default — `llm_auto_review/prompt_templates/.default_preset` (сейчас `deep`).

Default source diff полностью автоматизирован:

```bash
python3 llm_auto_review/git_review_prompt.py -p "<PRESET>" -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

Этот режим сам определяет base branch / fork-point текущей ветки и собирает diff. Source-флаги (`-n`, `-c`, `--base`, `--fork-point`) используются только когда пользователь явно их написал.

Single mode — основной production-сценарий. `/task.md` и `deep-thinking` — dev-инфраструктура meta-репозитория.
Multi/light режимы не входят в переносимый production runtime.
