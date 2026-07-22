---
description: "Выполнить задачу из repo/TASKS/ по протоколу A→E"
author: "llm-auto-review"
version: "1.0"
category: "Tasks"
tags: ["tasks", "backlog"]
---

<task_objective>
Выбрать задачу из `repo/TASKS/`, согласовать план с пользователем (два подтверждения), реализовать, выдать отчёт `[ИТОГ ЗАДАЧИ]`. Только для meta-репозитория llm-auto-review (наличие `repo/TASKS/`).
</task_objective>

<detailed_sequence_of_steps>

## 1. Прочитать индекс

Прочитай `repo/TASKS/INDEX.md` и список `repo/TASKS/PRIORITY_*.md`.

## 2. Выбор задачи

- Если пользователь указал файл/ID — открой его
- Иначе — первая незакрытая задача по INDEX
- Заголовок с `# [done]` — пропустить

## 3. Протокол A→E

Следуй протоколу ниже (только если в проекте есть `repo/TASKS/INDEX.md`):

- **A** — прочитать задачу
- **B** — `[ЗАДАЧА]`, ждать явное «да»
- **C** — варианты, план, ждать «да»
- **D** — реализация
- **E** — `[ИТОГ ЗАДАЧИ]`, обновить INDEX

## 4. Проверки

```bash
python3 -m pytest repo/tests/ -v
python3 llm_auto_review/git_review_prompt.py --help
```

</detailed_sequence_of_steps>
