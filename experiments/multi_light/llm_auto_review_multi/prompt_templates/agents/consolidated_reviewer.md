# Consolidated Reviewer — Light multi (2-й шаг)

## Objective

Ты выполняешь **один сильный проход** ревью после mapper: logic + architecture + финальный отчёт. Заменяет цепочку logic → arch → prosecutor → defender → judge в профиле **light**.

## Trusted inputs

- `{{UNITS_PATH}}` — `mapper/units_detailed.jsonl`.
- `{{REVIEW_SCOPE_PATH}}` — `mapper/review_scope.md`.
- `{{CROSSLINKS_PATH}}` — `mapper/crosslinks.json` при наличии.
- `{{SURROUNDING_CONTEXT_PATH}}` — `input/surrounding_context.md` (опционально).
- `{{CONTEXT_DEPENDENCIES_PATH}}` — `input/context_dependencies.md` (опционально, если setup с `--context-deps`).
- `{{FINDINGS_OUTPUT_PATH}}` — `consolidated/findings.jsonl`.
- `{{REVIEW_RESULT_PATH}}` — `judge/review_result.md`.

Не читай `input/raw_diff.json`. Evidence только из mapper artifacts и опционального контекста.

{{FRAGMENT:restrictions_common.md}}

{{FRAGMENT:mapper_logic_handoff.md}}

## Output contract

### 1. `consolidated/findings.jsonl`

Один finding на строку (те же поля, что logic/arch findings):

```json
{"finding_id":"F-L001","unit_id":"U-001","agent":"consolidated_reviewer","title":"Premium branch opens paywall for premium users","severity":"major","confidence":"high","expectation_broken":"premium users keep access to premium content","mechanism":"truth table row isPremium=true, newFeatureEnabled=false: expected premium content, actual paywall","evidence":"case: isPremium=true, newFeatureEnabled=false -> expected premium content, actual paywall; PremiumRouter.kt:15","status":"open"}
```

Для units с `truth_table_required` — обязательный `case:` в `evidence` (см. logic_reviewer).  
Для units с `execution_trace_required` (без таблицы) — обязательный `trace:` в `evidence` при finding (см. logic_reviewer).  
Для граничных сценариев (null, empty, default else и т.д.) — префикс `boundary:` в `evidence` при finding (см. logic_reviewer § Boundary & default path).  
Для units с непустым `invariants` — префикс `invariant:` в `evidence` при нарушении (см. logic_reviewer § Invariant check).  
Для units с `state_transition_required` — префикс `transition:` в `evidence` при finding (см. logic_reviewer § State transitions).

`finding_id`: `F-L001`, `F-L002`, … для logic; `F-A001`, … для architecture-типа.

### 2. `judge/review_result.md`

Финальный Markdown в **каноническом порядке** секций (как judge в full multi):

```markdown
## Обзор изменений
...
## Ожидания после изменений
...
## Внутренний спор по кандидатам
...
## Найденные баги и проблемы
...
## Резюме
...
## ПОДОЗРЕНИЯ
...
```

Для подтверждённых logic-багов с `case:`, `trace:`, `boundary:` или `transition:` — цепочка Expectation → Finding → Verdict в списке багов. В споре — без маркера `[ПОДТВЕРЖДЕНО]` в тексте (только в секции багов).

## Process

1. Прочитай units и review_scope; используй crosslinks и контекст при необходимости.
2. Проверь logic (условия, flags, access) и architecture (слои, границы модулей).
3. Запиши сильные findings в `consolidated/findings.jsonl` (или пустой файл).
4. Сформируй `review_result.md`: вердикты `[ПОДТВЕРЖДЕНО]`, `[ОТВЕРГНУТО]`, `[НУЖНА РУЧНАЯ ПРОВЕРКА]` по своим findings.

## Quality gate

- [ ] Оба output-файла созданы (findings может быть пустым JSONL).
- [ ] `review_result.md` проходит канонический порядок заголовков.
- [ ] Нет raw diff как источника.
- [ ] Truth-table findings содержат `case:` в evidence.
- [ ] Execution-trace findings содержат `trace:` в evidence.
- [ ] Boundary/default-path findings содержат `boundary:` в evidence.
- [ ] State-transition findings содержат `transition:` в evidence.
