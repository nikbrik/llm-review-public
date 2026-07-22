# PRIORITY G2 — Multi-пресеты (как single `-p extreme`)

**Статус:** deferred (отложено)  
**Тип:** FEAT  
**Родитель:** PRIORITY G, [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md)

---

## Цель

Наборы шаблонов для **multi** по аналогии с single presets: `default`, `extreme`, `arch_focus`, …

## Почему отложено

| Single | Multi |
|--------|-------|
| Один файл + `!!!` ключи | N агентов + fragments + JSONL schemas |
| `set_preset("extreme")` | Нужен **профиль**: шаги + `agents/*.md` + fragments |
| Один вызов LLM | Оркестрация между шагами |

Overhead не оправдан до стабилизации light-multi и intellect (E).

## Черновик модели (когда брать в работу)

```text
prompt_templates/profiles/
  default/agents/...
  extreme/agents/...
```

- CLI: `--profile extreme` → `PromptRegistry(base_dir=profiles/extreme)`
- OpenCode/Roo: `/review multi extreme`; Kilo: `/review-custom multi extreme`

## Критерии готовности (когда снимем deferred)

- [ ] Дизайн профилей согласован в ROADMAP/DECISIONS
- [ ] Реализация G1 (light-multi) стабильна
- [ ] Миграция fixtures + contract tests

## Действие сейчас

**Не начинать** без явного запроса владельца.
