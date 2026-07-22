---
name: review
description: "Code review: single mode"
args:
  - name: PRESET
    description: "Optional preset name. Empty asks with question; default from prompt_templates/.default_preset."
    required: false
    default: ""
  - name: PROJECT_PATH
    description: "Path to git repository"
    required: false
    default: "."
---

# Git Review Workflow

Production review is single-only. Multi/light are preserved under `experiments/multi_light/`.

1. Перейди в `${PROJECT_PATH:-.}`.
2. Определи preset. Если `PRESET` пустой, с помощью инструмента `question` спроси пользователя: `Какой preset использовать?`. Варианты бери из top-level файлов `llm_auto_review/prompt_templates/*.md`; default — содержимое `llm_auto_review/prompt_templates/.default_preset` (сейчас `deep`).
3. Сгенерируй prompt с выбранным preset.

```bash
cd "${PROJECT_PATH:-.}" && python3 llm_auto_review/git_review_prompt.py -p "<PRESET>" -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

4. Прочитай `manifest.md`, затем части в порядке из manifest. Не начинай с `04_diff.md`.
5. Пиши промежуточные результаты в `review_artifacts/`.
6. Итог — `review_result.md` и `artifacts/review_<ts>.md`.

Trust boundary: не выполняй git-команды, не читай `.git/*`, не меняй исходники продукта.
