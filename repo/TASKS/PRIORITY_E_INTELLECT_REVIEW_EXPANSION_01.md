# PRIORITY E — Расширение «интеллекта» multi-agent review

**Статус:** done (зонтик); реализация **E1–E4** закрыта — см. [INDEX.md](INDEX.md), [CHANGELOG.md](../../CHANGELOG.md)  
**Дата:** 2026-05-22  
**Источник:** обсуждение roadmap; пункт 3 «расширение интеллекта ревью»

---

## Цель

Углубить качество логического и финального ревью **без смены архитектуры**: OpenCode-оркестрация, файловые артефакты, Python только для git/setup/gates.

База уже есть: truth/decision tables в `mapper` + `logic_reviewer`, тег `truth_table_required`, тесты `repo/tests/test_logic_tables.py`.

---

## Одобренные направления

### E.1 — Logic tables → prosecutor

**Смысл:** обвинение опирается на явную строку таблицы, а не на «кажется багом».

| Что | Детали |
|-----|--------|
| Промпт `prosecutor.md` | Требовать для findings с `truth_table_required`: ссылку `case: var1=…, var2=… -> expected …, actual …` из logic findings |
| Контракт | Не менять JSON Schema cases без необходимости; усилить текст в `output_contracts.md` и quality gate |
| Проверка | Fixture prosecution case с `case:` в argument; тест на наличие инструкции в шаблоне |

### E.2 — Logic tables → judge

**Смысл:** финальный отчёт связывает ожидание, finding и вердикт.

| Что | Детали |
|-----|--------|
| Промпт `judge.md` | Для подтверждённых logic-багов — краткая сводка: expectation → finding → verdict (таблица или нумерованный блок в `review_result.md`) |
| Формат | Согласовать с существующими секциями `review_result.md` (не ломать `validate_review_result_markdown`) |
| Проверка | Пример в `output_contracts.md`; тест parity judge template |

### E.3 — Контекст шире grep

**Смысл:** mapper/downstream видят не только grep по diff, но и «кто вызывает / от чего зависит».

| Что | Детали |
|-----|--------|
| Исследование | tree-sitter / LSP / статический индекс символов — что реалистично в `llm_git_utils` без тяжёлых зависимостей |
| MVP | Расширить `context_grep` или добавить опциональный `--context-deps` в setup: callers/callees для изменённых символов |
| Ограничение | Только mapper (или setup) читает расширенный контекст; downstream по-прежнему без raw diff |

### E.4 — Обратная связь по findings (feedback loop)

**Смысл:** калибровка промптов и меньше повторяющихся false positive.

| Что | Детали |
|-----|--------|
| Формат | Разметка после human review: `accepted` / `false_positive` / `wontfix` (отдельный файл или поле lifecycle в findings — согласовать со schema) |
| Хранение | `artifacts/review_<ts>/meta/feedback.jsonl` или вне run — не коммитить секреты |
| Использование | v1: только накопление; v2: фрагмент в defender/judge «известные ложные паттерны» |

---

## Вне scope (явно)

- Python-оркестратор вместо OpenCode
- Новые specialist-агенты без нужды (security/perf — отдельные задачи)
- Смена JSON Schema без миграции fixtures и `test_contract_alignment`

---

## Порядок внедрения (рекомендуемый)

1. **E.1 + E.2** — только промпты и документация контрактов (низкий риск).
2. **E.3** — отдельный spike в `llm_git_utils`, флаг CLI.
3. **E.4** — после стабилизации формата в CI/ручном использовании.

---

## Критерии готовности (когда закрывать задачу)

- [ ] E.1: prosecutor template + output_contracts + тест на инструкцию
- [ ] E.2: judge template + пример в output_contracts + тест parity
- [ ] E.3: MVP расширенного контекста задокументирован в `review_input_contract.md`, опциональный флаг CLI
- [ ] E.4: формат feedback описан; минимальный writer/read path (можно manual)

---

## Ссылки

- [llm_auto_review/prompt_templates/agents/logic_reviewer.md](../../llm_auto_review/prompt_templates/agents/logic_reviewer.md)
- [llm_auto_review/prompt_templates/fragments/output_contracts.md](../../llm_auto_review/prompt_templates/fragments/output_contracts.md)
- [repo/target_docs/docs/prompting_techniques_guide.md](../target_docs/docs/prompting_techniques_guide.md) — structured output, verification
- [repo/tests/test_logic_tables.py](../tests/test_logic_tables.py)
