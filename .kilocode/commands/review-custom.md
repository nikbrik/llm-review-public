---
description: "Code review — single; optional preset, empty asks with question"
arguments: [preset]
mode: code
---

# /review-custom — Code Review

Production review is single-only. Multi/light are preserved under `experiments/multi_light/`.

1. Рабочая директория — корень git-репозитория.
2. Пресет — `$1`; если `$1` пустой, с помощью инструмента `question` спроси пользователя: `Какой preset использовать?`. Варианты бери из top-level файлов `llm_auto_review/prompt_templates/*.md`; default — содержимое `llm_auto_review/prompt_templates/.default_preset` (сейчас `deep`).

```bash
python3 llm_auto_review/git_review_prompt.py -p "<PRESET>" -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

3. Сверь `Пресет:` в CLI и `manifest.md`.
4. Читай `manifest.md`, затем части по порядку. Не начинай с `04_diff.md`.
5. Артефакты → `review_artifacts/`; итог → `review_result.md`.

Trust boundary: не выполняй git-команды, не читай `.git/*`, не меняй исходники продукта.
