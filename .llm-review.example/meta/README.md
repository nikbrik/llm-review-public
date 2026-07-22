# Meta — опционально

| Файл | Назначение |
|------|------------|
| `feedback.jsonl.example` | Образец human feedback после `judge/review_result.md` |

Активация:

```bash
cp feedback.jsonl.example feedback.jsonl
```

Контракт проверяется runtime-схемой `llm_auto_review/schemas/feedback.schema.json`.

Рекомендуется **не коммитить** `feedback.jsonl` в публичный репозиторий (локальная калибровка команды).
