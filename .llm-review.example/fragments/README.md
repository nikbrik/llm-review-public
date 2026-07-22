# Опциональные фрагменты `.llm-review/`

Каталог **не обязателен** при `platform: android` — bundle preset `platforms/default.md` уже покрывает базу.

## Файлы в примере

| Файл | Назначение |
|------|------------|
| **`platform_rules.md.example`** | Полные Android-правила для **multi** (`architecture_reviewer`). Переименуйте в `platform_rules.md` при полной подмене. |
| **`single_review_android.md.example`** | Справочник правил **single** (`-p semantic`, `-p extreme`). Не auto-load — только документация или форк пресетов. |

## `platform_rules.md` (multi-agent)

```bash
cp .llm-review.example/fragments/platform_rules.md.example \
   .llm-review/fragments/platform_rules.md
```

Содержимое собрано из `kotlin_rules.md`, `android_architecture_rules.md` и single-пресетов.

Без файла — одна строка в `.llm-review/platform`:

```text
android
```

## Single mode

Правила уже в bundle:

```bash
python3 llm_auto_review/git_review_prompt.py -p semantic -o review_prompt.md
python3 llm_auto_review/git_review_prompt.py -p extreme -n 5 -o review_prompt.md
```

Опционально читайте `single_review_android.md.example` как чеклист команды.
