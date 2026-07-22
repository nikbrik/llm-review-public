# Пример `.llm-review/` для целевого проекта

Шаблон конфигурации **в app-репозитории** (не в meta-репо `llm-review`).  
Скопируйте в **корень анализируемого git-проекта** рядом с `llm_auto_review/`:

```bash
cp -r .llm-review.example .llm-review
```

После копирования проверьте `platform` (ниже) и при необходимости добавьте в `.gitignore` проекта:

```gitignore
.llm-review/meta/feedback.jsonl
.llm-review/cache/
```

---

## Что внутри (Android по умолчанию)

| Файл | Назначение |
|------|------------|
| **`platform`** | Одна строка: `android` — preset для **architecture reviewer** (Clean Architecture, Compose, coroutines из bundle `platforms/default.md`). |
| **`branch_hierarchy.json`** | Опциональная политика auto-base: `master -> develop -> feature/* | bugfix/* | tests/*`. |
| `meta/feedback.jsonl.example` | Образец human feedback после ревью; переименуйте в `feedback.jsonl` при необходимости. |
| `fragments/README.md` | Описание фрагментов |
| `fragments/platform_rules.md.example` | **Multi:** полные Android-правила (из `kotlin_rules` + `android_architecture` + single-пресетов) |
| `fragments/single_review_android.md.example` | **Single:** справочник `-p semantic` / `-p extreme` (не auto-load) |

**Минимальная установка** (достаточно для большинства Android/Kotlin app):

```bash
mkdir -p .llm-review
echo android > .llm-review/platform
```

Без каталога `.llm-review/` инструмент тоже работает — подставится тот же Android preset из bundle.

## Auto-base для веток

Если проект использует веточную модель `master -> develop -> feature/* | bugfix/* | tests/*`,
оставьте `branch_hierarchy.json` как есть. Auto-base будет:

- для `develop` пробовать `master`;
- для `feature/*`, `bugfix/*`, `tests/*` пробовать `develop`;
- пропускать self-upstream вроде `origin/feature/name`;
- если parent уже влит merge-коммитом в child, исключать parent-only файлы из diff.

Если в проекте другая схема, измените `parents[].branches` и
`parents[].parent_candidates`. Явный `--base` всегда имеет приоритет.

---

## Другие платформы

| Стек | Содержимое `.llm-review/platform` | Примечание |
|------|-----------------------------------|------------|
| **Android / Kotlin app** | `android` | **Этот пример** |
| Kotlin-only backend в JVM | `kotlin` | Тот же preset, что `android` (`platforms/default.md`) |
| **iOS / Swift** | `ios` | Подставится `platforms/ios.md` |
| **KMP** | `android` или `ios` | Только для architecture reviewer; grep-контекст (`commonMain` / `*Main`) работает без отдельного id |

Пример для iOS:

```bash
mkdir -p .llm-review
echo ios > .llm-review/platform
```

---

## Multi-agent: архитектурные правила

По умолчанию: `platform: android` → bundle `platforms/default.md`.

Полный пример (Kotlin/Android + запреты из single `semantic`/`extreme`):

```bash
cp .llm-review.example/fragments/platform_rules.md.example \
   .llm-review/fragments/platform_rules.md
```

Файл **полностью заменяет** preset (не merge).

## Single-mode: Android-ревью

Пресеты в bundle уже содержат Android-only правила:

```bash
python3 llm_auto_review/git_review_prompt.py -p semantic -o review_prompt.md
python3 llm_auto_review/git_review_prompt.py -p extreme -o review_prompt.md
```

Справочник для команды (не подставляется автоматически):  
`fragments/single_review_android.md.example`

---

## Feedback (опционально)

```bash
cp .llm-review.example/meta/feedback.jsonl.example \
   .llm-review/meta/feedback.jsonl
```

Формат проверяется runtime-схемой `llm_auto_review/schemas/feedback.schema.json`.

---

## Документация

- `python3 llm_auto_review/git_review_prompt.py --help` — CLI и multi-agent
- `llm_auto_review/prompt_templates/fragments/platform_rules.md` — runtime fallback для platform rules
