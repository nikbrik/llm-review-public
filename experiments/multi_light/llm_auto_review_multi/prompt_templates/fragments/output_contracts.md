# Output-контракты для агентов

Все runtime-файлы пишутся внутри run directory. Каждый JSONL-файл содержит ровно один JSON-объект на строку. Не добавляй Markdown, комментарии или поясняющий текст в JSONL.

---

## 1. `mapper/units_detailed.jsonl` (пишет mapper)

```json
{"unit_id":"U-001","file":"PremiumRouter.kt","lines_old":"10-20","lines_new":"10-23","kind":"logic","intent":"switch premium routing to the new access flow","old_behavior":"premium users opened premium content directly","new_behavior":"premium users pass through the new access branch","expectations":["premium users keep access to premium content","non-premium users see the paywall"],"intent_gap":"","risk_tags":["access","if_else","feature_flag","truth_table_required"],"snippet":"if (isPremium) { openPremiumContent() } else if (newFeatureEnabled) { showTrial() } else { showPaywall() }"}
```

| Поле | Тип | Описание |
|------|-----|----------|
| `unit_id` | string | `U-000` для meta, далее `U-001`, `U-002`, ... |
| `file` | string | путь файла или `__meta__` для `U-000` |
| `lines_old` | string | диапазон строк в старом файле, пустая строка если неприменимо |
| `lines_new` | string | диапазон строк в новом файле, пустая строка если неприменимо |
| `kind` | string | `meta`, `logic`, `arch`, `naming`, `ui`, `config`, `test`, `other` |
| `intent` | string | что хотел сделать автор, без домыслов за пределами контекста |
| `old_behavior` | string | поведение до изменений |
| `new_behavior` | string | поведение после изменений |
| `expectations` | array[string] | конкретные проверяемые ожидания |
| `intent_gap` | string | расхождение intent vs реализация; пустая строка если расхождения нет |
| `risk_tags` | array[string] | `access`, `if_else`, `feature_flag`, `navigation`, `concurrency`, `security`, `data_contract`, `truth_table_required` (2+ условий — таблица; 2–3 vars полная, 4+ vars вместе с `pairwise_table`), `pairwise_table` (только с `truth_table_required`, 4+ vars — ICT pairwise + flag on/off), `execution_trace_required` (цикл/накопление/async без таблицы — симуляция на 2–3 входах), `state_transition_required` (navigation/lifecycle/route/state enum — таблица переходов state×event) |
| `invariants` | array[string] | опционально, 1–5 проверяемых правил «всегда истинно на любом пути»; для `access` / `feature_flag` / `data_contract` — минимум 1 или `intent_gap` |
| `snippet` | string | минимальный кодовый фрагмент, нужный downstream-агентам |

---

## 2. `logic/findings_logic.jsonl` и `architecture/findings_arch.jsonl`

```json
{"finding_id":"F-L001","unit_id":"U-001","agent":"logic_reviewer","title":"Premium branch opens paywall for premium users","severity":"major","confidence":"high","expectation_broken":"premium users keep access to premium content","mechanism":"truth table row isPremium=true, newFeatureEnabled=false: expected premium content, actual paywall","evidence":"case: isPremium=true, newFeatureEnabled=false -> expected premium content, actual paywall; PremiumRouter.kt:15","status":"open"}
```

| Поле | Тип | Описание |
|------|-----|----------|
| `finding_id` | string | `F-LXXX` для logic, `F-AXXX` для architecture |
| `unit_id` | string | ссылка на unit из mapper |
| `agent` | string | `logic_reviewer` или `architecture_reviewer` |
| `title` | string | краткий конкретный заголовок |
| `severity` | string | `critical`, `major`, `minor`, `info` |
| `confidence` | string | `high`, `medium`, `low` |
| `expectation_broken` | string | какое ожидание или архитектурное правило нарушено |
| `mechanism` | string | как именно проявляется проблема; для logic по таблице — краткая строка комбинации (`truth table row ...` или `(pairwise)` + пара флагов); для execution trace — краткий итог симуляции |
| `evidence` | string | файл/строка/snippet из mapper artifacts; для logic по таблице — `case: var1=..., var2=... -> expected ..., actual ...` (pairwise: `case: (pairwise) ...` допустимо в `evidence` или `(pairwise)` только в `mechanism`); для execution trace — `trace: input=... steps=... -> expected ..., actual ...`; для инварианта — `invariant: <rule> -> expected ..., actual ...`; для state transition — `transition: from=... event=... -> expected ..., actual ...`; для платформенного паттерна — `pattern: <symptom> -> expected ..., actual ...` |
| `status` | string | `open` для нового finding; lifecycle: `open`, `disputed`, `confirmed`, `dismissed` |

---

## 3. `prosecutor/prosecution_cases.jsonl`

```json
{"finding_id":"F-L001","position":"prosecution","argument":"case: isPremium=true, newFeatureEnabled=false -> expected premium content, actual paywall; the premium branch contradicts the mapped expectation and routes paying users to the paywall","scenario":"premium user opens premium section with newFeatureEnabled=false","why_bug":"paying users cannot access content they should receive","updated_severity":"critical","updated_confidence":"high"}
```

| Поле | Тип | Описание |
|------|-----|----------|
| `finding_id` | string | ссылка на finding |
| `position` | string | всегда `prosecution` |
| `argument` | string | доказательство; для `truth_table_required` — префикс `case: …`; для `execution_trace_required` — префикс `trace: input=… steps=… -> expected …, actual …`; для unit с `invariants` — префикс `invariant: <rule> -> expected …, actual …`; для `state_transition_required` — префикс `transition: from=… event=… -> expected …, actual …`; для платформенного паттерна — префикс `pattern: …` из logic finding |
| `scenario` | string | условия и действия, при которых проявляется проблема |
| `why_bug` | string | конкретная поломка |
| `updated_severity` | string | `critical`, `major`, `minor`, `info` |
| `updated_confidence` | string | `high`, `medium`, `low` |

---

## 4. `defender/defense_cases.jsonl`

```json
{"finding_id":"F-L001","position":"defense","argument":"the evidence does not show flag semantics outside this unit","alternative_explanation":"isPremium may name feature eligibility rather than subscription status","why_not_bug":"the branch could be correct if the mapper expectation is too strong","recommended_verdict":"needs_more_info"}
```

| Поле | Тип | Описание |
|------|-----|----------|
| `finding_id` | string | ссылка на finding |
| `position` | string | всегда `defense` |
| `argument` | string | контраргумент или честное признание бага |
| `alternative_explanation` | string | возможное корректное объяснение |
| `why_not_bug` | string | почему это может не быть багом |
| `recommended_verdict` | string | `confirmed`, `dismissed`, `needs_more_info` |

---

## 5. `judge/review_result.md`

Финальный Markdown-файл строго в таком порядке:

```markdown
## Обзор изменений
...
## Ожидания после изменений
...
## Внутренний спор по кандидатам
- F-L001: … → [ПОДТВЕРЖДЕНО]; expectation → case: … → verdict
...
## Найденные баги и проблемы
1. **F-L001** [ПОДТВЕРЖДЕНО] …
   - **Expectation:** …
   - **Finding:** case: isPremium=true, … -> expected …, actual …
   - **Verdict:** [ПОДТВЕРЖДЕНО] — …
...
## Резюме
...
## ПОДОЗРЕНИЯ
...
```

Для подтверждённых logic-багов с `case:`, `trace:` или `transition:` в evidence — в споре и в списке багов краткая цепочка **Expectation → Finding (строка case/trace/transition) → Verdict** без дополнительных заголовков `##`.
