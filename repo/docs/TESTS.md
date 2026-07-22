# Тесты — `repo/tests/`

Только для meta-репозитория **llm-review**. В app-проекте после копирования bundle этого каталога нет.

## Запуск

```bash
# предпочтительно (stdlib)
python3 -m unittest discover -s repo/tests -p 'test_*.py' -v

# опционально
python3 -m pytest repo/tests/ -v
```

Требования: Python 3.9+, `git` в PATH. Внешние pip-зависимости для основного набора не нужны; `jsonschema` опционален для части валидаторов.

## Layout

```text
repo/
  tests/
    conftest.py              # PYTHONPATH → llm_auto_review/
    test_git_review_prompt.py
    test_review_commands.py
    test_review_run.py       # gates, finalize-step
    test_repair_golden.py    # schema repair fixtures
    test_review_lab.py       # generated Kotlin branch lab
    test_llm_git_utils_context_grep.py  # Android/Swift/KMP batched grep + cache
    test_llm_git_utils_search_tool.py   # rg / git grep wrapper
    test_logic_tables.py
    test_pairwise_tables.py
    test_bug_patterns_fragment.py
    test_light_multi.py
    test_platform_rules.py
    test_e2e_pipeline.py
    fixtures/
      repair/                # broken/valid JSONL pairs
      logic_tables/
      light_multi/
      pipeline/
      review_input/
  review_lab/                # generated target repo scenarios (not copied to app repos)
```

## Группы по назначению

| Префикс / файл | Что проверяет |
|----------------|---------------|
| `test_git_review_prompt` | CLI, argparse, режимы |
| `test_review_run` | `step_status`, `finalize_step`, schema gates |
| `test_repair_golden` | broken → repaired JSONL без live LLM |
| `test_llm_git_utils_*` | diff, context_grep, base branch, sources |
| `test_prompt_registry` | рендер агентов, переменные |
| `test_e2e_pipeline` | сквозной multi/light smoke |
| `test_contract_alignment` | согласованность промптов и schemas |
| `test_review_lab` | генерируемый Kotlin target repo + branch graph для ручных LLM-прогонов |

## Fixtures

| Каталог | Сценарий |
|---------|----------|
| `fixtures/repair/` | Типичные поломки модели: extra field, missing required |
| `fixtures/logic_tables/` | Truth tables / prosecutor chain |
| `fixtures/light_multi/` | `--mode light` outputs |
| `fixtures/pipeline/` | Минимальный multi run |

## Review Lab

`repo/review_lab/` — opt-in лаборатория для проверки review-скрипта на
реалистичных Kotlin diff в отдельном generated git repo. Сценарии коммитятся как
обычные файлы, а ветки создаются локально в `.review-lab/repos/`.

```bash
python3 repo/review_lab/review_lab.py list
python3 repo/review_lab/review_lab.py build --scenario android_kotlin --force
python3 repo/review_lab/review_lab.py prepare --scenario android_kotlin --case premium_inversion --mode light
python3 repo/review_lab/review_lab.py prepare --scenario android_kotlin --case merge_main_advanced_regression --mode light --fast
python3 repo/review_lab/review_lab.py matrix --scenario android_kotlin --modes single,light --tags smoke --fast
python3 repo/review_lab/review_lab.py diagnose --scenario android_kotlin --modes single,light --base-policies explicit,auto --fast --force-build
python3 repo/review_lab/review_lab.py diagnose --scenario project_branch_hierarchy --modes single,light --base-policies explicit,auto --fast --force-build
```

`--fast` отключает grep/context-deps и подходит для smoke подготовки
`raw_diff.json`/prompts без live LLM. После реального `/review` используйте
`evaluate --case ... --run-dir ...`; отчёт пишется в
`meta/review_lab_evaluation.md` и `.json`.

Merge-cases используют `start` как физическую точку ответвления и `parent` как
ожидаемую review base. По умолчанию `prepare` передаёт `parent` в `--base`; флаг
`--auto-base` проверяет алгоритм автоопределения base. Для полного
deterministic-прогона используйте `diagnose --base-policies explicit,auto`: он
считает ошибками prepare failures и неверный `raw_diff.json`, но не требует live
LLM-output.

`project_branch_hierarchy` проверяет auto-base для схемы
`master -> develop -> epic/* -> feature/* | bugfix/* | tests/*`, включая merge
parent в feature branch.

Добавляя fixture, положите README в подкаталог при неочевидном формате.

## Ручная проверка CLI

```bash
python3 llm_auto_review/git_review_prompt.py --step mapper -o /tmp/run_manual/
ls /tmp/run_manual/input/
```

## Связанные документы

- User-facing контракт входа: [review_input_contract.md](../target_docs/docs/review_input_contract.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)
