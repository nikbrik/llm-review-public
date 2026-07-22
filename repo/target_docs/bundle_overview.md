# LLM Auto Review — production bundle

Скопируйте `llm_auto_review/` в корень целевого git-проекта. Текущий production-бандл single-only: CLI, git/context utils, single presets и platform fragments.

Multi/light runtime сохранён отдельно в `experiments/multi_light/` и не является штатной частью production-копии.

## Документация

| Файл | Содержание |
|------|------------|
| [../../llm_auto_review/README.md](../../llm_auto_review/README.md) | Инвентарь файлов и user manual |
| [docs/user_guide.md](docs/user_guide.md) | Single review через `/review` и CLI |
| [docs/platform_rules.md](docs/platform_rules.md) | `.llm-review/platform` и overlays |
| [docs/single_mode_presets.md](docs/single_mode_presets.md) | Single presets |
| [docs/structured_diff_contract.md](docs/structured_diff_contract.md) | Structured diff внутри prompt |

## Запуск

```bash
python3 llm_auto_review/git_review_prompt.py --help
python3 llm_auto_review/git_review_prompt.py
python3 llm_auto_review/git_review_prompt.py --no-split-phases
python3 llm_auto_review/git_review_prompt.py -p deep -n 5
```

Основной агентский путь:

```text
/review
/review <preset>
```

## Основные Модули

| Модуль | Назначение |
|--------|------------|
| `git/sources.py` | диапазон коммитов, fork-point, `--base` |
| `git/diff_format.py` | unified diff -> JSON/XML/Markdown |
| `git/executor.py` | запуск `git`, ошибки и CLI-логи |
| `context/grep.py` | surrounding context |
| `context/search.py` | batched symbol search |
| `context/index_tree_sitter.py` | optional tree-sitter index |
| `context/access_polarity.py` | подсказки по access/branch polarity |
| `run/state.py` | single run layout и `run_config.json` |
| `config/platform_rules.py` | `.llm-review/platform` и fragment overlays |

## `.llm-review/` В App-Репозитории

```text
.llm-review/
  platform              # android | ios | kotlin
  fragments/
    platform_rules.md   # optional override
```

Шаблон: [.llm-review.example/](../../.llm-review.example/).
