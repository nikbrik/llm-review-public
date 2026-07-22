# Релизы

## 1.2.0 (2026-05-22)

Минорный релиз линии **1.x**: single intellect (S1–S6), пресеты `base` / `deep` / `expect` / `debate`. Changelog: [CHANGELOG.md](../../CHANGELOG.md).

- Версия bundle: `llm_auto_review/__version__.py`, корневой [VERSION](../../VERSION)
- Тег: `v1.2.0`

## 1.1.0 (2026-05-22)

Минорный релиз линии **1.x** после GA 1.0.0. Changelog: [CHANGELOG.md](../../CHANGELOG.md).

- Версия bundle: `llm_auto_review/__version__.py`, корневой [VERSION](../../VERSION)
- Тег: `v1.1.0`

## 1.0.0 (2026-05-22)

Первая стабильная версия (**GA**). Использование в app-репо — `python3 llm_auto_review/git_review_prompt.py --help`; расширенный гайд — [user_guide.md](../target_docs/docs/user_guide.md).

- Changelog: [CHANGELOG.md](../../CHANGELOG.md)
- Версия bundle: `llm_auto_review/__version__.py`, корневой [VERSION](../../VERSION)
- Тег: `v1.0.0`

Проверка версии CLI:

```bash
python3 llm_auto_review/git_review_prompt.py --version
```

После 1.0 новые задачи ведутся в `repo/TASKS/` как **1.x**; breaking changes — только **2.0**.
