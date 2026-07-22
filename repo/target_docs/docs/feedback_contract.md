# Human Feedback

Human feedback injection больше не входит в production single bundle.

Прежний контракт `feedback.jsonl`, schema validation и auto-injection в agent prompts сохранены в экспериментальной копии:

```text
experiments/multi_light/
```

Для production single review повторяющиеся false positives лучше фиксировать в preset/fragments или project overlay `.llm-review/fragments/platform_rules.md`.
