# PRIORITY L — Снятие Roo Code с поддержки bundle

**Статус:** planned (будущее, **не сейчас**)  
**Тип:** CHORE  
**Источник:** [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md) §2.8

---

## Решение диалога

Владелец: **Roo не удалять** в текущем цикле. Снятие — «планы на будущее», bundle `.roo/` **остаётся**.

## Когда выполнять

Только после явного подтверждения владельца и обновления ROADMAP.

## Scope (когда наступит)

| Действие |
|----------|
| Удалить `.roo/` из переносимого bundle |
| Убрать Roo из `user_guide`, README, DECISIONS |
| Обновить `test_review_commands.py` |
| Оставить redirect: multi/single → OpenCode/Kilo |

## Не делать сейчас

- Не удалять `.roo/commands/`
- Не помечать Roo как deprecated в user-facing docs без согласия

## Критерии готовности (на будущее)

- [ ] Подтверждение владельца в ROADMAP
- [ ] Нет ссылок на `.roo/` в bundle copy table
- [ ] pytest green
