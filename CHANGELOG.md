# Changelog

Формат основан на [Keep a Changelog](https://keepachangelog.com/). Версионирование — [SemVer](https://semver.org/).

## [Unreleased]

### Changed

- **Runtime compatibility:** CLI и тестовый bundle поддерживают Python 3.9+; аннотации не ломают системный macOS `python3`.

- **Semantic gate import:** `gate_step` загружает `review_semantic_gate` только для шагов `mapper`/`logic`; `--step mapper` завершает `setup` без semantic gate; при отсутствии модуля — понятная ошибка (обновить `llm_auto_review/` или `--no-semantic-gate`).

- **Trust boundary:** явные запреты git-операций в агенте (включая `cherry-pick`, `merge`, `commit`, …) и правок исходников продукта; фрагмент `review_trust_boundary.md`, обновлены IDE-команды, skills и `manifest.md` single mode.

- **Runtime bundle minimization:** `llm_auto_review/` теперь содержит только активный single runtime; старые single-шаблоны `semantic` / `adversarial` сохранены в `repo/prompt_templates_archive/`, `base.md` удалён.

### Added

- **Mapper gate:** auto `units_normalize` при `--finalize-step mapper` — diff-shaped JSONL (`path`, `status`, `lines_added`, …) приводится к `units_detailed.schema` (как `cases_normalize` для prosecutor/defender).

- **Findings gate:** auto `findings_normalize` при `--finalize-step logic|architecture|consolidated` — review-shaped JSONL (`category`, `description`, `suggested_fix`) приводится к `findings.schema.json`.

- **Access DEF→USE:** фрагмент `access_def_use.md` (ожидания DEF/USE/OUTCOME, таблица полярности, VQ_use/VQ_polar) во всех single-пресетах через `single_execution_guards.md`; mapper/logic reviewer — полный snippet и инварианты; `input/access_polarity_hints.md` при setup/mapper (статический триггер DEF vs `!` на USE).
- **Context engine CX1:** batched grep (≤25 имён на search), path scoping (Kotlin package + KMP source sets), symbol cache (`meta/symbol_index_cache.json`, `.llm-review/cache/symbol_index/<HEAD>.json`); предпочтение `rg`, fallback `git grep`. CLI: `--no-context-cache`; env `GREP_BATCH_SIZE`.
- **Context engine CX2:** опциональный tree-sitter индекс Kotlin (`pip install tree-sitter tree-sitter-kotlin`); `--context-engine auto|grep|tree-sitter` (default **auto** → tree-sitter при установленных extras, иначе batched grep); `--context-deps` использует индекс или batched rg/git grep.

### Changed

- **Dynamic presets:** active presets определяются top-level файлами `llm_auto_review/prompt_templates/*.md`; default для запуска без `-p` задаёт `.default_preset` (`debate` в текущем bundle); built-in aliases/removal hints убраны.
- **Single preset set:** в production оставлены `debate`, `expect`, `deep`, `extreme`; `semantic` и `adversarial` архивированы вне runtime discovery.
- **Итог ревью:** для `debate`, `expect`, `deep` задан короткий визуальный формат `review_result.md` с таблицей статуса, стабильными маркерами `✅` / `⚠️` / `❌`, цветовым риском `🟢` / `🟡` / `🟠` / `🔴` и развёрнутым блоком только для найденных багов; `extreme` оставлен подробным.
- **Run directory naming:** единый stem `artifacts/review_<YYYYMMDD_HHMMSS>/` для **single**, **multi** и **light**; прежний `run_<ts>` → `review_<ts>`.
- **Итог ревью:** обязательный `artifacts/review_<ts>.md` (имя каталога + `.md`); stub при setup/single split.
- **Single presets / diff format:** убраны устаревшие инструкции про маркеры `УДАЛЕНО`/`ДОБАВЛЕНО` в `02_HOWTO_BODY`; единый фрагмент `diff_format_intro.md` + JSON в `04_diff.md` (`type`: `added`/`removed`/`context`, поле `text`).
- **Single mode recall:** фрагмент `single_execution_guards.md` во всех пресетах; scope hints в manifest/footer (early exit запрещён при >1 файла или >40 строк diff).
- **`debate`:** early exit только на тривиальном diff; phase3/phase4 — **каждый** `[FAIL]`, без лимита 3–5.
- **`deep`:** 4 фазы hardcore-верификации (инвентаризация → проверка логики/типов → deep dive); без семантических ожиданий и секции «Ожидания» в output.
- **`expect`:** anti-lazy правила фазы 2.


Минорный релиз линии **1.x**: intellect в single-пресетах (линия S) и канонические имена пресетов.

### Added

- **Single intellect (S):** фрагмент `single_intellect_core.md` — pairwise (4+ флагов), BVA, execution trace, state transitions, `bug_patterns` (по триггеру в diff); подстановка фрагментов при загрузке пресетов.

### Changed

- **Single presets renamed:** `base`, `deep`, `expect`, `debate`. Алиасы: `prompt`, `extreme`, `arch1_1`, `arch1_2`.
- **`deep`:** убрана квота «10+ багов»; чеклист по релевантным участкам diff; качество > количество.
- **`expect` / `debate`:** порог pairwise; intellect core; в `debate` — опора спора на артефакт фазы 3.
- Версия bundle и CLI: `1.2.0` (`VERSION`, `__version__.py`, `pyproject.toml`).

## [1.1.0] — 2026-05-22

Минорный релиз линии **1.x** после GA 1.0.0. Поведение CLI и bundle без breaking changes; новые фичи — по задачам в `repo/TASKS/` (G2, L — отложены).

### Changed

- Версия bundle и CLI: `1.1.0` (`VERSION`, `__version__.py`, `pyproject.toml`).

## [1.0.0] — 2026-05-22

Первая стабильная версия, готовая к использованию в целевых git-проектах (Android / KMP / iOS).

### Added

- **Single mode** — пресеты `prompt`, `extreme`, `arch1_*`; авто fork-point; surrounding context (grep).
- **Full multi-agent** — mapper → logic ∥ architecture → prosecutor → defender → judge; schema gates (`--finalize-step`); repair в SKILL.
- **Light multi** — mapper + consolidated reviewer (2 LLM-шага).
- **Truth / decision tables** — `truth_table_required` в mapper; обязательные `case:` в logic, prosecutor, judge.
- **Platform rules** — Android / iOS presets, overlay `.llm-review/`.
- **Structured diff** — `input/raw_diff.json` (schema v1), опционально markdown/xml.
- **Context deps** — `--context-deps` для usages символов.
- **Human feedback v2** — inject `false_positive` / `wontfix` из `feedback.jsonl` в logic/defender промпты.
- **Selective adversarial (default)** — P/D только по `meta/adversarial_scope.json`; auto-build после architecture; `--adversarial full` opt-out.
- **IDE bundles** — OpenCode, Kilo (`.kilocode/` + `.kilo/`), Roo, Cline (single); пример `.llm-review.example/`.

### Documentation

- [repo/target_docs/docs/user_guide.md](repo/target_docs/docs/user_guide.md) — расширенный гайд; в app-репо справка через `python3 llm_auto_review/git_review_prompt.py --help`.
- [repo/ROADMAP_DIALOGUE.md](repo/ROADMAP_DIALOGUE.md) — решения и история.
- [repo/docs/TESTS.md](repo/docs/TESTS.md) — 247+ pytest в meta-репо.

### Explicitly out of scope for 1.0

- CI/CD orchestration (`opencode serve`, GitLab pipeline).
- Cursor IDE bundle.
- Multi-пресеты как single `-p` (deferred).

[1.2.0]: https://github.com/nikbrik/llm-review/releases/tag/v1.2.0
[1.1.0]: https://github.com/nikbrik/llm-review/releases/tag/v1.1.0
[1.0.0]: https://github.com/nikbrik/llm-review/releases/tag/v1.0.0
