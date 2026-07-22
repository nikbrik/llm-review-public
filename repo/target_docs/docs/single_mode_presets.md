# Пресеты single mode

Шаблоны в top-level `prompt_templates/*.md` — **single mode** (`python3 llm_auto_review/git_review_prompt.py -p <preset>`).

**Принцип:** один файл = один полный шаблон. Общие fragments допускаются для single guards/platform rules, но production preset должен работать без agent pipeline.
Default для запуска без `-p` задаёт `prompt_templates/.default_preset`.

## Пресеты

Активные пресеты определяются динамически: добавили top-level `<name>.md` — появился `-p <name>`. Убрали файл — preset исчез из runtime.

| Пресет | Файл | Назначение |
|--------|------|------------|
| `debate` | `debate.md` | Default; intent + expect-поток + спор top 5–8; короткий визуальный итог |
| `attack` | `attack.md` | Семантические ожидания + внутренний спор top 5–8 |
| `expect` | `expect.md` | Intent → ожидания из кода → проверка; короткий визуальный итог |
| `deep` | `deep.md` | Intent → hotspot + `CHECK-N`, intellect в файле; короткий визуальный итог |
| `extreme` | `extreme.md` | Монолитная дотошность, без фазы ожиданий |
| `semantic` | `semantic.md` | Семантические ожидания: PR/нейминг сильнее, финальная проверка по коду |

Алиасов нет: убрали файл — preset исчез из runtime.
`base.md` удалён.

## Multi/light

Multi/light не входят в production presets. Сохранённая экспериментальная копия находится в `experiments/multi_light/`.

## Добавление своего пресета

1. Создайте `prompt_templates/myname.md` с блоками `!!! 01_KEY_REVIEWER_ROLE` … `!!! 07_OUTPUT_FORMAT`.
2. Весь текст инструкций — **в этом файле** (не полагайтесь на скрытые фрагменты для single).
3. Если шаблон должен быть default, запишите `myname` в `prompt_templates/.default_preset`.
4. При многофазности упоминайте файлы `phaseN_name.md` прямо в шаблоне; manifest/footer подхватят их динамически.
