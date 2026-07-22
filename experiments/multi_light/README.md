# Experimental Multi/Light Review

Этот каталог сохраняет прежний дорогой multi/light runtime как заготовку для будущего проекта.
Production-бандл `llm_auto_review/` теперь single-only; штатный OpenCode `/review` тоже запускает только single review.

Состав:

- `llm_auto_review_multi/` — полная копия runtime с agent prompts, schemas, gates, normalizers, feedback и context deps.
- `.opencode/agents/` — прежние OpenCode subagents.
- `.opencode/skills/review-flow/` — прежний multi-agent skill.
- `.opencode/commands/review.md` — прежняя multi/light команда для справки.
- `.kilo/`, `.kilocode/`, `.roo/`, `.cursor/` — прежние multi/light IDE entrypoints для справки.

Запуск вручную из корня целевого репозитория:

```bash
python3 experiments/multi_light/llm_auto_review_multi/git_review_pipeline.py --mode light --step mapper -o artifacts/review_$(date +%Y%m%d_%H%M%S)/
python3 experiments/multi_light/llm_auto_review_multi/git_review_pipeline.py --mode multi --step mapper -o artifacts/review_$(date +%Y%m%d_%H%M%S)/
```

Важно: это не production path. Перед переносом обратно нужно отдельно решить стоимость, UX, тесты и упаковку.
