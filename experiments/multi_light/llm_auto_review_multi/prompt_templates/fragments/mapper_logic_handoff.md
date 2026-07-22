## Mapper ↔ Logic handoff (обязательно в multi)

**Mapper:** ты готовишь карту; **logic reviewer** не читает raw diff — только твои `units_detailed.jsonl`, `review_scope.md`, `crosslinks.json`.

### Mapper обязан передать

| Сигнал в unit | Что logic сделает |
|---------------|-------------------|
| `truth_table_required` | Полная таблица (2–3 vars) или pairwise (4+ / `pairwise_table`); finding с `case:` при расхождении |
| `execution_trace_required` (без truth table) | 2–3 входа, finding с `trace:` |
| `state_transition_required` | Таблица переходов, finding с `transition:` |
| `invariants[]` | Проверка каждого правила, finding с `invariant:` |
| `access` + access-boolean | `snippet` с **DEF и всеми USE** в method; иначе logic не увидит инверсию |
| непустой `intent_gap` | Приоритетный кандидат в bug для logic |

В `review_scope.md` заполни секции **Units**, **Intellect checklist**, **Ограничения** (шаблон в `mapper.md`) — logic начинает с checklist.

### Logic обязан выполнить

1. Прочитать `review_scope.md` → список units с intellect-тегами.
2. Для **каждого** такого unit — соответствующий блок Process (таблица / trace / transition / invariant).
3. **Пустой** `findings_logic.jsonl` допустим только если по **всем** релевантным units проверка завершена и расхождений нет (не «пропустил шаг»).
4. При расхождении `expectations` vs `new_behavior` / непустой `intent_gap` — finding с `case:`/`trace:`/…, не молчание.

Post-step `--finalize-step mapper` и `--finalize-step logic` включают **semantic gate** (см. ошибки gate): пропущенные теги или пустой logic при tagged units → `failed`.
