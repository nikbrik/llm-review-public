# Парковка идей (icebox)

Идеи из обсуждений, обзоров литературы и «а что если», которые **не попали** в активный бэклог [`TASKS/INDEX.md`](../TASKS/INDEX.md) (очередь P1–P6 и др.).  
Файл для IDE и meta-репо: чтобы **не терять** мысли между релизами.

| Статус | Значение |
|--------|----------|
| **queued** | Уже есть задача в `repo/TASKS/` — см. INDEX |
| **parked** | Осознанно отложено; можно оживить задачей |
| **rejected** | Не планируем (принцип проекта) |
| **hypothesis** | Нужна проверка на реальных PR |

**Как оживить идею:** скопировать блок → создать `repo/TASKS/PRIORITY_<X>_*.md` → строка в INDEX → `/task`.

**Intellect v2 (P1–P6):** **done** — зонтичная спека [PRIORITY_P_INTELLECT_PROMPTING_V2_01.md](../TASKS/PRIORITY_P_INTELLECT_PROMPTING_V2_01.md), детали в [CHANGELOG.md](../../CHANGELOG.md).

**Intellect → single (S1–S6):** **done** (2026-05-22) — `single_intellect_core.md`, пресеты `deep`/`expect`/`debate`; см. CHANGELOG [Unreleased].

---

## A. Prompting / intellect — не вошло в P1–P6

### A.1 Отложено осознанно (parked)

| Идея | Источник | Почему не сейчас | Когда имеет смысл вернуться |
|------|----------|------------------|----------------------------|
| **Self-consistency** — 2–3 независимых прогона logic, merge по пересечению | CoT ensembling, обсуждение v1.1 | ~2–3× токены и время на full multi | Если P1–P6 не снизят FP; только для `critical` units |
| **MCTS-Judge / test-time scaling** — дерево проверок, много rollouts | [MCTS-Judge](https://arxiv.org/html/2502.12468) | Нужен orchestration + бюджет; против лёгкого пайплайна | Отдельный экспериментальный режим `--judge-deep` |
| **Sandbox execution** — реальный запуск тестов/kotlin compile для verifier | SolidCoder, self-execution simulation | Python = данные; sandbox = инфра, CI, секреты | Отдельный optional hook, не в core bundle |
| **Simulated execution только в judge** — LLM «прогоняет» тесты в голове | MCTS-Judge, CoSm | Риск галлюцинаций; P1 trace только в logic с `trace:` | После метрик FP на P1 |
| **Chain-of-Verification (CoVe)** — judge строит проверочные вопросы к каждому finding | prompting guide §6.3 | Увеличивает длину judge; нет fixture-оценки | Задача P7 при росте «уверенных» FP в judge |
| **Полная truth table 2^n** при 5+ флагах | Decision table testing | Взрыв токенов | **Заменено** задачей P5 (pairwise) |
| **Few-shot каталог** (10+ BAD/GOOD) в каждый агент | Few-shot with negative examples | Раздувает контекст Cline/OpenCode | P6 — один фрагмент; расширять по платформам точечно |
| **Отдельный pass «только correctness»** | DEV checklist multi-pass | Уже logic ∥ architecture | Не нужно, если границы агентов чёткие |
| **Meta-prompting** — LLM улучшает шаблоны по метрикам FP | Meta-prompting | Нет стабильной offline-метрики в meta-репо | После накопления `feedback.jsonl` + разметки |
| **Auto-CoT** — автогенерация reasoning-демо в промпт | Auto-CoT | Поддержка демо; риск устаревания | Когда появится корпус размеченных findings |
| **Program-Aided (PAL)** — решение через псевдокод/скрипт в промпте | PAL | Для review редко; лучше trace | Nested numeric logic в domain-слое |
| **Maieutic prompting** — согласование предпосылок перед выводом | Advanced CoT | Дублирует mapper expectations | Если P2 invariants недостаточно |
| **Tree-of-Thought в mapper** — несколько разбиений diff на units | ToT | Дорого; mapper один проход | Только для гигантских PR (opt-in) |
| **Directional stimulus** без структуры | «Подумай про concurrency» | Слабее, чем tag + block | Уже частично в `risk_tags` |

### A.2 Single-mode only (parked)

Не входят в multi P*; отдельная линия **S*** при запросе.

| Идея | Заметка |
|------|---------|
| Multi-pass single: correctness → security → perf (3 файла prompt) | Чеклист [DEV](https://dev.to/spyrae/ai-code-review-checklist-correctness-security-performance-readability-32pg) |
| Truth table / trace в `extreme.md` / `semantic` | **queued** → линия **S** ([PRIORITY_S_INTELLECT_SINGLE_SYNC_01.md](../TASKS/PRIORITY_S_INTELLECT_SINGLE_SYNC_01.md), S1–S6) |
| Feedback inject в single (`-p extreme`) | E5 только multi; symmetry с `.llm-review/meta/feedback.jsonl` |
| Skeleton-of-Thought для длинного `review_result.md` | Сначала скелет секций, потом заполнение |
| Prompt chaining: extract expectations → review → summarize | Три вызова LLM в одном workflow Cline |

### A.3 Контекст и RAG (parked / hypothesis)

| Идея | Статус | Заметка |
|------|--------|---------|
| Semantic retrieval по codebase (embeddings) вместо grep | hypothesis | E3 сделал `--context-deps`; embeddings — другой cost model |
| «Knowledge map» 20+ bug patterns как в hybrid paper | частично → **P6** | Полный граф правил не делаем |
| Summarize entire module into mapper context | hypothesis | Риск stale + injection из комментариев |
| Multimodal: UI screenshot + diff | hypothesis | Вне 1.0; отдельный продуктовый трек |

### A.4 Feedback и калибровка (parked)

| Идея | Статус | Заметка |
|------|--------|---------|
| ML retrain / embeddings на `feedback.jsonl` | rejected для 1.x | E4/E5 — ручной JSONL + inject |
| Авто-writer feedback из judge verdict | parked | Writer CLI; сейчас manual edit |
| Severity-weighted precision offline harness | parked | [Evaluating LLM reviewers](https://dev.to/prakharsingh_17/evaluating-llm-code-reviewers-an-offline-harness-for-precision-recall-and-routing-880) |
| Confidence gate: не публиковать finding ниже порога | hypothesis | Нужен scalar confidence в schema |
| FP cluster → auto-suggest новый invariant | hypothesis | После P2 |

---

## B. Продукт, IDE, инфра — из roadmap (не intellect)

См. также [DECISIONS.md](../TASKS/DECISIONS.md).

| Идея | Статус | Где зафиксировано |
|------|--------|------------------|
| Cursor bundle | rejected | PRIORITY F отменено |
| CI/CD + `opencode serve` | rejected | ROADMAP §2.2 |
| Python multi-orchestrator | rejected | ROADMAP |
| Global `git-review` binary | rejected | DECISIONS |
| Observability / metrics export | rejected | DECISIONS |
| Multi-пресеты как `-p` для multi | deferred | [G2](../TASKS/PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md) |
| Roo deprecation | planned | [L](../TASKS/PRIORITY_L_ROO_DEPRECATION_01.md) |
| Cline native multi workflow | rejected | multi → OpenCode/Kilo; H2 sync only |
| Real pytest generation from findings | hypothesis | Вне trust boundary mapper |
| Commit `feedback.jsonl` в team private repo | process | user_guide: не в публичный репо |

---

## C. Закрыто в 1.x (не дублировать задачами)

| ID | Статус | Где смотреть |
|----|--------|--------------|
| P1–P6 | **done** | [CHANGELOG.md](../../CHANGELOG.md), [INDEX.md](../TASKS/INDEX.md), [P spec](../TASKS/PRIORITY_P_INTELLECT_PROMPTING_V2_01.md) |

---

## D. Шаблон новой записи (копировать в конец)

```markdown
### YYYY-MM-DD — Краткое название

- **Статус:** parked | hypothesis | rejected
- **Идея:** …
- **Почему не задача:** …
- **Триггер для задачи:** …
```

---

## Ссылки

- [prompting_techniques_guide.md](../target_docs/docs/prompting_techniques_guide.md) — полный каталог техник
- [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md) — исторические решения
- [CHANGELOG.md](../../CHANGELOG.md) — релиз 1.0.0
