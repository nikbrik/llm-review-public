---
description: "Задача из repo/TASKS/ — протокол A→E (только meta-репозиторий)"
arguments: [task_id]
mode: code
---

# /task — Протокол выполнения задачи

Только если в проекте есть `repo/TASKS/INDEX.md`.

Протокол A→E:

- **A** — выбрать и прочитать `repo/TASKS/PRIORITY_*.md` (или `$1` / указанный ID)
- **B** — `[ЗАДАЧА]`, ждать «да»
- **C** — план, ждать «да»
- **D** — реализация + проверки
- **E** — `[ИТОГ ЗАДАЧИ]`, обновить `INDEX.md`

Проверки: `python3 -m pytest repo/tests/ -v`, `python3 llm_auto_review/git_review_prompt.py --help`.
