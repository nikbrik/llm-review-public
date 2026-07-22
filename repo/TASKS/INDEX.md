# Index задач

**Текущий релиз 1.2.0 (2026-05-22).** GA **1.0.0** закрыл бэклог v1; **1.1.0** — multi intellect **P1–P6**; **1.2.0** — single intellect **S1–S6** и пресеты `base`/`deep`/`expect`/`debate`. Changelog: [CHANGELOG.md](../../CHANGELOG.md).

Аудит prompt/review architecture (приоритеты B/C/D) **завершён** (2026-05).  
Roadmap диалога: [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md).  
Сводка решений: [DECISIONS.md](DECISIONS.md).

## Где искать документацию

| Тема | Где |
|------|-----|
| Использование в целевом проекте | [repo/target_docs/docs/user_guide.md](../target_docs/docs/user_guide.md) |
| Review input / diff | [repo/target_docs/docs/review_input_contract.md](../target_docs/docs/review_input_contract.md) |
| Single mode пресеты | [repo/target_docs/docs/single_mode_presets.md](../target_docs/docs/single_mode_presets.md) |
| Platform rules (iOS, overlay) | [repo/target_docs/docs/platform_rules.md](../target_docs/docs/platform_rules.md) |
| Проверки | [repo/docs/TESTS.md](../docs/TESTS.md) |
| Идеи вне очереди (icebox) | [repo/docs/IDEAS_PARKING.md](../docs/IDEAS_PARKING.md) |

## Выполнено (сводка, файлы задач удалены)

История и обоснования — [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md), [CHANGELOG.md](../../CHANGELOG.md).

| Блок | ID | Кратко |
|------|-----|--------|
| IDE / platform | H, H2, I, I2, J, J2, K | Cline rules/workflows; platform iOS/Android; reliability gates; Kilo bundle |
| Intellect v1 | E1–E4, E5, N | Truth tables → prosecutor/judge; `--context-deps`; feedback.jsonl + inject v2; selective P/D |
| Light-multi | G1 | `--mode light` (mapper + consolidated) |
| Intellect v2 | P1–P6 | Trace, BVA, invariants, state transitions, pairwise, bug-pattern fragments |
| Intellect → single | S1–S6 | `deep`/`expect`/`debate`: intellect core, алиасы пресетов; релиз **1.2.0** |
| Single execution | SE1 | Split prompt по умолчанию: каталог `artifacts/review_<ts>/`, manifest, `meta/run_config.json`, `--no-split-phases` |
| Single execution | SE2 | Early exit в `debate` после фазы 2 без `[FAIL]` / сильного `[UNCERTAIN]` |
| Single execution | SE3 | Лимит спора в `debate`: 5–8 → 3–5 кандидатов |
| Context engine | CX1, CX2 | Batched grep + scope + cache; optional tree-sitter Kotlin; `--context-engine auto` (default), `--no-context-cache` |

Зонтичные спеки (архив намерений): [PRIORITY_E_INTELLECT_REVIEW_EXPANSION_01.md](PRIORITY_E_INTELLECT_REVIEW_EXPANSION_01.md), [PRIORITY_P_INTELLECT_PROMPTING_V2_01.md](PRIORITY_P_INTELLECT_PROMPTING_V2_01.md), [PRIORITY_G_LIGHT_MULTI_01.md](PRIORITY_G_LIGHT_MULTI_01.md).

## Активный бэклог (файлы в `repo/TASKS/`)

| ID | Файл | Статус | Описание |
|----|------|--------|----------|
| G2 | [PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md](PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md) | **deferred** | Multi-пресеты (как single `-p`) |
| L | [PRIORITY_L_ROO_DEPRECATION_01.md](PRIORITY_L_ROO_DEPRECATION_01.md) | **planned** | Снятие Roo (не сейчас) |
| Q | [PRIORITY_Q_AST_DEFENDER_CONTEXT_01.md](PRIORITY_Q_AST_DEFENDER_CONTEXT_01.md) | **planned / R&D** | AST/local-scope defender context вместо grep-only counter-evidence |

Спеки-зонтики (не implementation-очередь): E, G, P — см. таблицу «Выполнено».

**Single execution (SE*):** обратная связь KiloCode; SE1 закрыт (2026-05-23): split по умолчанию; SE2 закрыт (2026-05-23): early exit в `debate`; SE3 закрыт (2026-05-23): лимит кандидатов спора 3–5.

## Конвенция новых задач

Файл `repo/TASKS/PRIORITY_<X>_<NAME>_<NN>.md` + строка в этот INDEX. После выполнения — удаление файла задачи, строка в «Выполнено» здесь и при необходимости запись в ROADMAP/CHANGELOG.
