# Документация bundle (user-facing)

Каталог хранится в meta-репозитории как справка для переносимого runtime bundle. В prod target копируется только `llm_auto_review/`; для быстрой справки в target используйте `python3 llm_auto_review/git_review_prompt.py --help`.

| Документ | Назначение |
|----------|------------|
| [user_guide.md](user_guide.md) | Главный гайд: `/review`, CLI, presets |
| [review_input_contract.md](review_input_contract.md) | Single prompt diff/context contract |
| [platform_rules.md](platform_rules.md) | Android / iOS / KMP |
| [single_mode_presets.md](single_mode_presets.md) | Пресеты `-p` |
| [feedback_contract.md](feedback_contract.md) | Experimental human feedback note |
| [structured_diff_contract.md](structured_diff_contract.md) | Structured diff в prompt |
| [prompting_techniques_guide.md](prompting_techniques_guide.md) | Приёмы промптов |

Документация для **разработчиков инструмента** (тесты, CONTRIBUTING, миграции) — `repo/docs/`.
