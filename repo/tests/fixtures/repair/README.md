# Golden fixtures: schema repair loop

Сценарии для регрессии **gate / `--finalize-step`** без live LLM.

| Сценарий | broken | repaired | Шаг |
|----------|--------|----------|-----|
| mapper diff-shaped (raw_diff fields) | `mapper_units_diff_shaped.jsonl` | auto `units_normalize` в gate | `mapper` |
| mapper extra property | `mapper_units_extra_field.jsonl` | auto `units_normalize` в gate | `mapper` |
| logic extra property | `logic_findings_extra_field.jsonl` | auto `findings_normalize` в gate | `logic` |
| architecture review-shaped (`category`, `description`, `suggested_fix`) | `arch_findings_review_shaped.jsonl` | auto `findings_normalize` в gate | `architecture` |
| prosecutor findings-shaped | `prosecutor_cases_findings_shaped.jsonl` | auto `cases_normalize` в gate | `prosecutor` |

Типичные поломки модели: пропущенное required-поле, `additionalProperties` в JSONL.

Тесты: `test_repair_golden.py` (см. [repo/docs/TESTS.md](../../docs/TESTS.md)).
