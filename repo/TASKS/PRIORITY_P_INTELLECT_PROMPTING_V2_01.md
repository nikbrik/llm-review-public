# PRIORITY P — Intellect prompting v2 (зонтичная спека)

**Статус:** done (очередь P1–P6 закрыта 2026-05-22; файлы подзадач удалены, см. [INDEX.md](INDEX.md))  
**Тип:** RESEARCH / FEAT  
**Родитель:** [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md), [prompting_techniques_guide.md](../target_docs/docs/prompting_techniques_guide.md)
**Контекст:** релиз **1.0.0** закрыл бэклог v1; truth/decision tables доказали ценность structured reasoning.

---

## Цель

Систематически усилить **поиск logic-багов** в multi-agent пайплайне теми же принципами, что сделали таблицы успешными: **внутреннее исчисление → сжатый артефакт в JSONL**, без «интуитивного» чтения diff.

## Выбранные техники (внедрять)

| ID | Техника | SE-аналог | Почему в проект |
|----|---------|-----------|-----------------|
| P1 | Chain of Simulation / mental trace | Пошаговая симуляция | Закрывает циклы, off-by-one, порядок вызовов — там, где **нет** truth table |
| P2 | Инварианты (pre/post) | Design by contract | «Никогда не должно» на всех путях; дополняет таблицу по **комбинациям** |
| P4 | Boundary / equivalence | BVA, EP | Default `else`, null, empty, 0 — классические пропуски |
| P3 | Таблица переходов | State machine testing | Navigation, lifecycle, screen flow |
| P5 | Pairwise combinations | Combinatorial reduction | 4+ флагов без взрыва 2^n |
| P6 | Pattern injection | Hybrid symbolic hints | Направляющий каталог типовых Kotlin/Swift багов |

## Отклонено / отложено (осознанно)

Краткая таблица ниже; **полный список** (single-mode, RAG, infra, гипотезы) — [repo/docs/IDEAS_PARKING.md](../docs/IDEAS_PARKING.md).

| Техника | Решение | Причина |
|---------|---------|---------|
| Self-consistency (2× logic pass) | **parked** | 2× токены; сначала дешёвые structured техники |
| MCTS-Judge / test-time scaling | **rejected** (core) | Нужен runtime execution; против «Python = данные» |
| Отдельный correctness-only single pass | **не нужно** | Уже есть logic vs architecture split |
| Полная таблица 2^n при 5+ флагах | **заменено** | P5 pairwise + partial table |
| Few-shot каталог в каждый промпт | **частично** | Только 1 BAD/GOOD в P6 fragment, не раздуваем контекст |

## Общие правила реализации (все P*)

1. **Mapper** — новые `risk_tags` / поля + требования к `snippet`.
2. **Logic reviewer** — обязательный внутренний шаг; в JSONL — префиксы `case:`, `trace:`, `invariant:`, `transition:` (по типу).
3. **Prosecutor / judge** — цитировать те же префиксы (как для `case:` в E1/E2).
4. **Schema** — расширять `units_detailed.schema.json` / `findings.schema.json` только при необходимости; иначе conventions в `risk_tags`.
5. **Тесты** — `repo/tests/test_logic_tables.py` стиль: rendered prompt + fixtures.
6. **Вне scope** — single-mode пресеты (отдельный follow-up при запросе).

## Порядок очереди 1.x

```text
P1 (trace) → P4 (BVA, быстрый) → P2 (invariants, schema) → P3 (state) → P5 (pairwise) → P6 (patterns)
```

P4 можно параллельно с P1 (только `logic_reviewer.md`).

## Ссылки

- [logic_reviewer.md](../../llm_auto_review/prompt_templates/agents/logic_reviewer.md) — truth tables (эталон)
- [mapper.md](../../llm_auto_review/prompt_templates/agents/mapper.md)
- Chain of Simulation: [arXiv:2401.09074](https://arxiv.org/html/2401.09074v4)
- Decision tables (классика): см. обсуждение v1.0 / user_guide § multi
