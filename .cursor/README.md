# Cursor IDE — LLM Auto Review

Production `/review` is single-only. Multi/light assets are preserved under `experiments/multi_light/`.

| Путь | Назначение |
|------|------------|
| `commands/review.md` | `/review` single review |
| `commands/deep-thinking.md` | `/deep-thinking` — протокол глубокого анализа |
| `commands/task.md` | `/task` — протокол A→E для `repo/TASKS/` |
| `rules/llm-auto-review.mdc` | Trust boundary при работе с review-артефактами |
| `rules/deep-thinking.mdc` | `@deep-thinking` / Apply Intelligently -> канонический skill |
| `rules/task.mdc` | `@task` / Apply Intelligently -> протокол A→E |

Справка CLI: `python3 llm_auto_review/git_review_prompt.py --help`.
