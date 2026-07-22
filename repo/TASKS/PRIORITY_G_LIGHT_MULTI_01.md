# PRIORITY G — Light multi (2 шага) и пресеты multi-agent

**Статус:** spec (зонтик); реализация G1 **done** (см. [CHANGELOG.md](../../CHANGELOG.md)); пресеты → [G2](PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md)  
**Дата:** 2026-05-22

---

## G.1 Light multi — одобрено

### Идея

Упрощённый multi-agent: **2 шага вместо 6**, гибче настраивается, чем длинная цепочка subagent-ов.

```text
setup + mapper          →  units, scope, crosslinks
consolidated reviewer   →  findings + финальный review_result.md (или findings + короткий judge)
```

Полный пайплайн (logic ∥ architecture → prosecutor → defender → judge) остаётся для тяжёлых PR; light — opt-in (`/review light`, `--profile light`, флаг CLI — уточнить при реализации).

### Зачем

| Полный multi (6+) | Light multi (2) |
|-------------------|-----------------|
| Максимальная глубина, спор сторон | Баланс: structured units + один сильный проход |
| Дорого по времени/токенам | Дешевле, ближе к single по стоимости |
| Жёсткий граф агентов | Один «толстый» шаблон второго шага — проще менять стиль ревью |

### Черновик реализации (когда дойдём)

1. `prompt_templates/agents/consolidated_reviewer.md` — читает mapper artifacts, пишет `findings.jsonl` и/или сразу `judge/review_result.md` (контракт зафиксировать).
2. `.opencode` (и `.roo` при необходимости) — subagent `consolidated-reviewer`, skill-ветка `review-flow-light` или флаг в SKILL.
3. `STEP_ORDER` / `review_run.py` — профиль `light`: `setup`, `mapper`, `consolidated` (3 шага с setup).
4. Тесты: fixtures + gate на output второго шага.

### Вне scope первой итерации

- Замена single mode
- Удаление полного multi

---

## G.2 Multi-пресеты (как single `-p extreme`) — отложено

### Идея пользователя

Как в single mode подменяются файлы `prompt.md` / `extreme.md`, так же для multi — **наборы шаблонов** под тип ревью (arch-only, security-heavy, fast-logic, …).

### Почему сложнее single

| Single | Multi |
|--------|-------|
| Один файл, `!!!` ключи | Несколько агентов + фрагменты + схемы JSONL |
| `set_preset("extreme")` | Нужен **профиль**: какие шаги, какие `agents/*.md`, какие `fragments/` |
| Один вызов LLM | Оркестрация и контракты между шагами |

### Возможная модель (на будущее)

```text
prompt_templates/profiles/
  default/agents/...
  extreme/agents/...
  arch_focus/agents/...
```

- CLI: `--profile extreme` → `PromptRegistry(base_dir=profiles/extreme)` + конфиг шагов пайплайна.
- OpenCode/Roo: `/review multi extreme` → тот же профиль.

**Сейчас не делаем** — overhead; достаточно зафиксировать идею здесь.

---

## Связь с другими задачами

- **PRIORITY E** (intellect): truth tables, prosecutor/judge — для **полного** multi; light-multi может унаследовать только mapper + упрощённый consolidated prompt.
- **Platform rules** (iOS/Android overlay): общие `fragments/`, не отдельный multi-профиль на первом этапе.

---

## Критерии готовности (light-multi)

- [ ] Профиль `light` в CLI и документации
- [ ] 2 шага после setup: mapper → consolidated
- [ ] SKILL/команды: явный opt-in, не ломает `/review multi` (full)
- [ ] Schema gate на output consolidated шага
- [ ] Smoke-тест в `repo/tests/`
