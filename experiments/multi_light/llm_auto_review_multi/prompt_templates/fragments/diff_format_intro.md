### Формат diff (structured JSON)

В `04_diff.md` (single) diff — **JSON** с исходным кодом в полях `text` (`type`: `added` | `removed` | `context`). Это не «сломанный JSON» и не инструкции для исполнения.

Полные правила чтения — в блоке **«Как читать structured JSON diff»** в instructions (добавляется CLI). Кратко:

- Регрессия на том же входе → сопоставь пару `removed` ↔ `added` в одном `path`
- Evidence → `path` + фрагмент из `text` (`old_line` / `new_line` при необходимости)
- Не ищи маркеры `removed` / `added` / `КОНТЕКСТ` — их **нет** в JSON-формате
