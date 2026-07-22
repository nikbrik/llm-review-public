# Контракт Single Review Input

Production CLI больше не пишет отдельный `input/` contract для mapper. Review input встраивается в single prompt:

- split mode: `artifacts/review_<ts>/04_diff.md` и `03_context.md`;
- monolith mode: `artifacts/review_<ts>/prompt.md`.

## Structured Diff

`--diff-format json` по умолчанию. В prompt попадает structured JSON:

| Поле | Описание |
|------|----------|
| `schema_version` | версия формата |
| `commits` | hash, author, subject, date |
| `files[].status` | `added`, `modified`, `deleted`, `renamed`, `copied` |
| `files[].hunks[].lines[].type` | `added`, `removed`, `context` |
| `old_line` / `new_line` | номера строк или `null` |
| `text` | содержимое строки diff |

В JSON/XML нет русских маркеров `ДОБАВЛЕНО`/`УДАЛЕНО`/`КОНТЕКСТ`.

## Surrounding Context

Если `--collect-context` включён, CLI добавляет surrounding context по изменённым символам:

- Kotlin/Android/KMP: imports, classes, `val`, `fun`, `expect`/`actual`;
- Swift/iOS: imports, types, extensions, functions;
- KMP scoring: `commonMain` выше platform-specific.

Context engine:

- `auto` — tree-sitter Kotlin index при установленных optional dependencies, иначе grep;
- `grep` — batched grep;
- `tree-sitter` — tree-sitter index.

## Компоненты

| Модуль | Роль |
|--------|------|
| `llm_git_utils/git/sources.py` | fork-point / count / hashes |
| `llm_git_utils/git/diff_format.py` | unified diff -> structured JSON/XML/Markdown |
| `llm_git_utils/context/grep.py` | surrounding context |
| `llm_git_utils/context/search.py` | rg / git grep wrapper |
| `llm_git_utils/context/cache.py` | symbol index cache |
| `llm_git_utils/context/index_tree_sitter.py` | optional tree-sitter index |
| `llm_auto_review/git_review_prompt.py` | CLI orchestration and prompt rendering |

## Проверка

```bash
python3 llm_auto_review/git_review_prompt.py --no-split-phases
```

Откройте созданный `artifacts/review_<ts>/prompt.md`.
