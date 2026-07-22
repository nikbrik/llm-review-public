# Зафиксированные решения (roadmap)

Полная история и обоснования: [ROADMAP_DIALOGUE.md](../ROADMAP_DIALOGUE.md).

| Тема | Решение | Статус |
|------|---------|--------|
| **Релиз 1.0** | GA 2026-05-22; SemVer; тег `v1.0.0` | **released** |
| **Релиз 1.1** | Minor 2026-05-22; линия 1.x; тег `v1.1.0` | **released** |
| **Релиз 1.2** | Minor 2026-05-22; single S + preset rename; тег `v1.2.0` | **released** |
| **iOS / platform rules** | `.llm-review/platform` + overlay `fragments/platform_rules.md` | **done** |
| **Локальная оркестрация (OpenCode)** | agents + `review-flow` SKILL; не дублировать Python/CI | **done** |
| **CI/CD (GitLab, `opencode serve`, Actions)** | Вне scope | **не планируется** |
| **Reliability multi** | `--finalize-step`, repair в SKILL | **done** |
| **Light-multi** (mapper + consolidated, 2 шага) | Одобрено | **done** (G1, CHANGELOG) |
| **PRIORITY E** (intellect v1) | tables → prosecutor/judge; context; feedback | **done** (E1–E4) |
| **Feedback v2** | Inject `feedback.jsonl` в multi-промпты | **done** (E5) |
| **Селективный P/D** | **default** selective; scope после architecture; `--adversarial full` opt-out | **done** (N) |
| **Cline workflow review** | Малый батч sync `.clinerules/` | **done** (H2) |
| **Intellect prompting v2** | P1 trace, P4 BVA, P2 invariants, P3 state, P5 pairwise, P6 patterns | **done** → [P spec](PRIORITY_P_INTELLECT_PROMPTING_V2_01.md) |
| **Single preset names** | `base`, `deep`, `expect`, `debate` + алиасы старых имён | **done** (2026-05-22) |
| **Intellect → single presets** | S1–S6: core fragment, `deep`/`expect`/`debate` | **done** (релиз 1.2.0) |
| **Идеи icebox** | Всё отложенное из обсуждений | [IDEAS_PARKING.md](../docs/IDEAS_PARKING.md) |
| **Multi-пресеты** | Профили для multi как single `-p` | **deferred** → [G2](PRIORITY_G2_MULTI_PROFILE_PRESETS_02.md) |
| **Global bin** | Не делаем | закрыто |
| **Observability / tech-debt** | Skip | закрыто |
| **Cursor** | Запрещён в bundle | **done** (удалён) |
| **Cline** | Rules + `/review.md` single; multi → OpenCode/Kilo | **done** |
| **Roo** | Оставляем в bundle | **done**; снятие → [L](PRIORITY_L_ROO_DEPRECATION_01.md) (будущее) |
| **Kilo Code** | `.kilocode/` + `.kilo/` | **done** |
| **Single execution (SE)** | Footer + `review_artifacts/` + IDE commands | **partial** (2026-05-23); SE1–SE3 → [INDEX](INDEX.md) |
| **Context engine (CX1/CX2)** | CX1: batched grep + scope + cache; CX2: optional tree-sitter Kotlin, `--context-engine auto` (default) | **done** (2026-05-25) |
| **repo/docs/migration** | Удалён | **done** |
| **Консолидация PR** | Один PR #21 | **draft** |
