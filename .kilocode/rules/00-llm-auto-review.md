# LLM Auto Review

Инструмент готовит **single review prompt из git** и поддерживает:

| Режим | Когда | Команда |
|-------|--------|---------|
| **Single** | Ревью ветки | `/review-custom` |
| **Задачи meta-репо** | `repo/TASKS/` | `/task` |

- CLI: `python3 llm_auto_review/git_review_prompt.py`
- Промпты агентов: `llm_auto_review/prompt_templates/`
- Multi/light сохранены отдельно: `experiments/multi_light/`

Single mode — основной production-сценарий.

## Execution guarantee (single mode)

После генерации промпта LLM **обязан**:

1. Переключиться в режим выполнения (промпт — инструкции, не справочник).
2. Создать todo-лист фаз из секции «ИНСТРУКЦИЯ ПО ВЫПОЛНЕНИЮ» в промпте.
3. Прочитать промпт полностью (по секциям, если большой).
4. Последовательно пройти все фазы; промежуточные артефакты — в `<review_…>/review_artifacts/`.
5. Записать итог в `<review_…>/review_result.md` (каталог с `manifest.md`).

Если ревью не завершено — не останавливайся на чтении промпта.
