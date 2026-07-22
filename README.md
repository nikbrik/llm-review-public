# LLM Auto Review

Production-бандл для подготовки **single-mode LLM code review**: git diff -> structured prompt, surrounding context, agent `/review`.

Multi/light сохранены отдельно как эксперимент: `experiments/multi_light/`.

## Что Копировать В Другой Проект

| Копировать | Назначение |
|------------|------------|
| `llm_auto_review/` | production runtime: CLI, git/context utils, single presets |
| `.opencode/` | OpenCode `/review` single-only + dev `/task`/`deep-thinking` |
| `.clinerules/` | Cline review rules/workflows + dev task workflow |
| `.roo/`, `.kilocode/`, `.kilo/`, `.cursor/` | если нужны соответствующие IDE commands |
| `.llm-review.example/` -> `.llm-review/` | optional project policy/platform overlays |

Не копировать: `repo/`, packaging/tests/tasks. Это meta-часть текущего репозитория.

## Быстрый Старт

Основной путь через агента:

```text
/review
/review <preset>
```

Прямой CLI, если нужен один prompt-файл без разбиения:

```bash
python3 llm_auto_review/git_review_prompt.py --no-split-phases
```

## Режимы

| Режим | Статус | Итог |
|-------|--------|------|
| Single | production | `artifacts/review_<ts>/manifest.md`, `review_artifacts/`, `review_result.md` |
| Multi | experimental | `experiments/multi_light/` |
| Light | experimental | `experiments/multi_light/` |

Подробный user manual и инвентарь файлов: [llm_auto_review/README.md](llm_auto_review/README.md).

## Структура

```
├── llm_auto_review/          # production single runtime
├── .opencode/                # OpenCode /review plus dev task/deep-thinking
├── .clinerules/              # Cline review rules plus dev task workflow
├── experiments/multi_light/  # preserved multi/light prototype
└── repo/                     # meta docs/tests/packaging
```

CLI help: `python3 llm_auto_review/git_review_prompt.py --help`
