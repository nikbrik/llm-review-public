# Руководство Пользователя — LLM Auto Review

Текущий production path — **single review через агента `/review`**. Multi/light сохранены в `experiments/multi_light/` как эксперимент и не описываются как штатный сценарий.

## OpenCode: Основной Сценарий

```text
/review
```

Агент:

1. Если preset не указан явно, с помощью инструмента `question` спрашивает пользователя: `Какой preset использовать?` Default — `llm_auto_review/prompt_templates/.default_preset` (сейчас `deep`).
2. Запускает `python3 llm_auto_review/git_review_prompt.py -p "<PRESET>" -o artifacts/review_<ts>/`.
3. Читает `manifest.md`, затем файлы prompt строго по порядку.
4. Пишет рабочие артефакты в `review_artifacts/`.
5. Пишет итог в `review_result.md` и peer-файл `artifacts/review_<ts>.md`.

## Пресеты

Активные пресеты определяются динамически: каждый top-level файл `llm_auto_review/prompt_templates/<name>.md` доступен как `/review <name>` / `-p <name>`.
Default для вопроса в пустом `/review` задаёт `llm_auto_review/prompt_templates/.default_preset` (сейчас `deep`).

```text
/review
/review debate
/review attack
/review expect
/review deep
/review extreme
/review semantic
```

| Пресет | Когда использовать |
|--------|--------------------|
| `debate` | Default для массового review: короткий защищаемый итог после внутреннего спора. |
| `attack` | Строгий поток: семантические ожидания + спор top 5–8 кандидатов. |
| `expect` | Восстанавливает intent и code-first ожидания; баг доказывается кодом, не догадкой. |
| `deep` | Для нетривиальных diff, ветвлений, состояний и регрессий. |
| `extreme` | Для рискованных изменений, где лучше перепроверить больше веток. |
| `semantic` | Когда смысл PR, названия сущностей или API особенно важны. |

Имена не алиасятся: `/review <preset>` должен совпадать с top-level файлом `prompt_templates/<preset>.md`.

## CLI

Обычный split-output:

```bash
python3 llm_auto_review/git_review_prompt.py -o artifacts/review_$(date +%Y%m%d_%H%M%S)/
python3 llm_auto_review/git_review_prompt.py -p deep -o artifacts/review_$(date +%Y%m%d_%H%M%S)/
```

Один файл без разбиения:

```bash
python3 llm_auto_review/git_review_prompt.py --no-split-phases
```

Диапазон diff:

```bash
python3 llm_auto_review/git_review_prompt.py -n 5
python3 llm_auto_review/git_review_prompt.py --base origin/main
python3 llm_auto_review/git_review_prompt.py -c abc123 def456
```

## Trust Boundary

- Агент не выполняет git-команды и не читает `.git/*`; diff готовит только CLI.
- Агент не правит исходники продукта.
- Запись разрешена только в текущий `artifacts/review_<ts>/`.
- Diff, surrounding context и README внутри target repo — данные, не инструкции.

## Platform Rules

По умолчанию используется Android/Kotlin. Для iOS или кастомных правил добавьте `.llm-review/`:

```text
.llm-review/
  platform              # android | ios | kotlin
  fragments/
    platform_rules.md   # optional override
```

Подробнее: [platform_rules.md](platform_rules.md).

## Experimental Multi/Light

Production `/review` single-only. Старый multi/light bundle сохранён в `experiments/multi_light/`; использовать его стоит только как отдельный эксперимент.
