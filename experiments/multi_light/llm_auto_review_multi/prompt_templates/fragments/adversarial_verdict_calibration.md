## Adversarial verdict calibration (prosecutor / defender / judge)

Цель спора — отсеять **слабые** findings, а не обнулить сильные. Наличие defense case ≠ баг опровергнут.

### Уровни доказательства prosecution

| Уровень | Признак в `prosecution_cases.jsonl` | Сила |
|---------|-------------------------------------|------|
| **S** | В `argument` есть `case:`, `trace:`, `invariant:` или `transition:` **и** `updated_confidence` = `high` | Конкретный сценарий expected/actual |
| **A** | Тот же префикс + `medium`, или сильный arch-довод по `expectation_broken` + snippet из unit | Сильный, но без полной таблицы |
| **B** | Только расплывчатые формулировки без префиксов | Слабый — допустимы dismiss / ручная проверка |

### Правила для defender

1. **`dismissed`** — только если ты **опроверг** конкретную строку S/A (другая комбинация, другой expected/actual, или цитата из `units_detailed.jsonl` `snippet`/`expectations`, показывающая согласованность кода с ожиданием).
2. **Запрещено** ставить `dismissed` только из:
   - переинтерпретации naming (`isPremium` «может означать…») без ссылки на snippet;
   - «возможно, бизнес-логика другая» без контр-примера в artifacts;
   - «mapper expectation слишком сильный» без показа, что код выполняет expectation из unit.
3. Если prosecution **S** и ты не можешь привести контр-строку `case:`/`trace:`/… или цитату snippet — ставь **`confirmed`** (согласен с обвинением) или **`needs_more_info`** (что именно проверить вручную), **не** `dismissed`.
4. В `argument` / `alternative_explanation` при `dismissed` или `needs_more_info` укажи **`unit_id`** и короткую цитату из `snippet` или expectation, на которой строится позиция.
5. Массовый `dismissed` на все cases без разбора — нарушение quality gate.

### Правила для judge

1. **`recommended_verdict` defender — не вердикт.** Ты сравниваешь **содержание** `argument` prosecution и defense, опираясь на findings + `units_detailed.jsonl`.
2. **`[ОТВЕРГНУТО]`** — только если defense **победил по существу**: опроверг строку S/A или показал ошибку в таблице/ожидании со ссылкой на unit. Одна фраза «оспорено» / «defender сильнее» без разбора `case:` — недостаточно.
3. Prosecution **S** + defense только naming/догадки → **`[ПОДТВЕРЖДЕНО]`** (если finding и units согласуются) или **`[НУЖНА РУЧНАЯ ПРОВЕРКА]`**, **не** `[ОТВЕРГНУТО]`.
4. Prosecution **S** + defense `confirmed` → **`[ПОДТВЕРЖДЕНО]`**.
5. Prosecution **S** + defense `dismissed` без контр-цитаты из artifacts → трактуй defense как слабый → **`[ПОДТВЕРЖДЕНО]`** или **`[НУЖНА РУЧНАЯ ПРОВЕРКА]`**, не автоматический reject.
6. В секции спора для S-уровня **обязательно** процитируй строку `case:`/`trace:`/… из prosecution и ответ defense (или «defense не опроверг строку …»).
