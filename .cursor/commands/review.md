# /review — Code Review

Production review is single-only. Multi/light are preserved under `experiments/multi_light/`.

Аргумент после `/review` — optional preset. Если аргумент пустой, перед запуском с помощью инструмента `question` спроси пользователя: `Какой preset использовать?`. Варианты бери из top-level файлов `llm_auto_review/prompt_templates/*.md`; default — содержимое `llm_auto_review/prompt_templates/.default_preset` (сейчас `deep`).

Активные пресеты определяются динамически: top-level файлы `llm_auto_review/prompt_templates/*.md`.
Не используй алиасы: имя preset должно совпадать с файлом без `.md`.

Всегда передавай выбранный preset:

```bash
python3 llm_auto_review/git_review_prompt.py -p "<PRESET>" -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

Прочитай `manifest.md`, затем части в порядке из manifest. Не начинай с `04_diff.md`.
Артефакты — `review_artifacts/`; итог — `review_result.md` и `artifacts/review_<ts>.md`.

Trust boundary: не выполняй git-команды, не читай `.git/*`, не меняй исходники продукта.
