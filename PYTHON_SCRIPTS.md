# Python Scripts Inventory

Обновлено: 2026-06-02.

В таблицы включены все Python-файлы репозитория: production runtime, сохраненный эксперимент multi/light, review lab и тесты. Package marker-файлы `__init__.py` тоже перечислены, потому что они влияют на импорт и структуру пакетов.

## Production runtime: `llm_auto_review/`

| Файл | Что делает | Зачем нужен |
| --- | --- | --- |
| `llm_auto_review/git_review_prompt.py` | Основной CLI: выбирает git diff, собирает контекст, рендерит single-mode prompt и создает `artifacts/review_<ts>/`. | Это главный запуск production-review без multi-agent пайплайна. |
| `llm_auto_review/llm_git_utils/config/platform_rules.py` | Определяет платформу ревью и выбирает fragments: project overlay, `.llm-review/platform`, auto-detect по diff, run config или default. | Подключает правильные Android/Kotlin/iOS ограничения и bug patterns к prompt. |
| `llm_auto_review/llm_git_utils/context/access_polarity.py` | Ищет подозрительные расхождения boolean access-переменных между DEF и USE в добавленных строках diff. | Добавляет reviewer-у ранние подсказки про инверсии условий доступа. |
| `llm_auto_review/llm_git_utils/context/cache.py` | Хранит cache для symbol index/context search. | Ускоряет повторный поиск определений символов в рамках run или репозитория. |
| `llm_auto_review/llm_git_utils/context/grep.py` | Собирает surrounding context через `git grep` по связанным Kotlin/Swift/KMP символам. | Дает LLM не только diff, но и близкий код, где эти типы и функции используются. |
| `llm_auto_review/llm_git_utils/context/index_tree_sitter.py` | Опционально строит tree-sitter индекс Kotlin-символов. | Улучшает точность поиска определений, если tree-sitter зависимости установлены. |
| `llm_auto_review/llm_git_utils/context/search.py` | Оборачивает `rg` и `git grep` для batch-поиска файлов и строк. | Общий низкоуровневый поиск для контекстных движков. |
| `llm_auto_review/llm_git_utils/git/diff_format.py` | Парсит unified diff, commit log и статусы файлов; строит structured JSON/XML/Markdown diff; может запускаться как CLI. | Превращает сырой git diff в стабильный формат, удобный для LLM и тестов. |
| `llm_auto_review/llm_git_utils/git/executor.py` | Единая точка запуска git-команд, обработки ошибок и печати CLI-логов. | Централизует таймауты, ошибки и безопасное взаимодействие с git. |
| `llm_auto_review/llm_git_utils/git/sources.py` | Выбирает источник diff: fork-point, последние N коммитов или конкретные hashes; определяет base branch. | Делает review range воспроизводимым и защищает от ревью неправильного диапазона. |
| `llm_auto_review/llm_git_utils/run/state.py` | Создает single-run layout, `run_config.json`, manifest/result paths и peer result stub. | Обеспечивает стабильную структуру `artifacts/review_<ts>/` для CLI и агента. |

## Experimental multi/light runtime: `experiments/multi_light/llm_auto_review_multi/`

| Файл | Что делает | Зачем нужен |
| --- | --- | --- |
| `experiments/multi_light/llm_auto_review_multi/git_review_pipeline.py` | Тонкий experimental entrypoint, который добавляет bundle в `sys.path` и вызывает `git_review_prompt.main()`. | Сохраняет старую команду запуска multi/light пайплайна. |
| `experiments/multi_light/llm_auto_review_multi/git_review_prompt.py` | Экспериментальный CLI для multi/light: собирает diff, контекст, run config, prompts и artifacts. | Это сохраненная версия прежнего дорогого multi-agent review runtime. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/config/feedback.py` | Загружает, объединяет, фильтрует и форматирует `feedback.jsonl` / known false positives. | Позволяет встраивать человеческую обратную связь в prompt calibration. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/config/platform_rules.py` | Определяет платформу и выбирает platform rules/restrictions/bug patterns. | Дает multi/light agent prompts правильный platform-specific контекст. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/context/access_polarity.py` | Ищет DEF/USE polarity mismatch для access boolean-ов. | Подсказывает multi/light reviewer-ам возможные инверсии access logic. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/context/cache.py` | Кэширует symbol-to-file индекс для grep/tree-sitter context engines. | Снижает стоимость повторного поиска контекста. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/context/deps.py` | Собирает dependency context: какие файлы используют символы из измененного кода. | Расширяет multi/light анализ за пределы прямого diff. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/context/grep.py` | Собирает surrounding context через `git grep` с Kotlin/Swift/KMP эвристиками. | Формирует `input/surrounding_context.md` для mapper/setup. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/context/index_tree_sitter.py` | Опционально индексирует Kotlin-символы через tree-sitter. | Повышает качество context lookup, когда доступен tree-sitter. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/context/search.py` | Оборачивает `rg` / `git grep` для batch-поиска совпадений. | Низкоуровневый поисковый слой для context и deps. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/git/diff_format.py` | Парсит и форматирует unified diff в structured JSON/XML/Markdown. | Дает mapper-у и агентам стабильный diff contract. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/git/executor.py` | Единая обертка над git-командами и CLI logging. | Согласует ошибки, таймауты и сообщения для всего bundle. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/git/sources.py` | Определяет base branch/fork-point и собирает diff/commits/statuses. | Защищает multi/light pipeline от неверного review range. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/cases_normalize.py` | Нормализует prosecution/defense JSONL, если модель выдала findings-shaped записи. | Делает gate repair мягче и приводит данные к `cases.schema`. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/findings_normalize.py` | Нормализует logic/architecture findings JSONL к `findings.schema`. | Исправляет типичные LLM-ошибки формы перед schema gate. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/input.py` | Пишет канонические `input/` artifacts: raw diff, structured diff, context, deps, polarity hints, meta. | Фиксирует единый вход для mapper и setup шагов. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/selective_adversarial.py` | Выбирает findings, которые должны пройти prosecutor/defender scope. | Экономит multi/light проходы и фокусирует спор на важных подозрениях. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/semantic_gate.py` | Делает semantic checks для mapper и logic outputs. | Ловит не только JSON Schema ошибки, но и содержательные пропуски анализа. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/state.py` | Управляет run layout, step status, schema gates и single/multi/light order. | Дает pipeline устойчивое состояние, resume и проверку обязательных outputs. |
| `experiments/multi_light/llm_auto_review_multi/llm_git_utils/run/units_normalize.py` | Нормализует mapper `units_detailed.jsonl`, если модель скопировала diff-shaped поля. | Приводит mapper output к `units_detailed.schema`. |
| `experiments/multi_light/llm_auto_review_multi/prompt_templates/validators.py` | Валидирует JSONL по schemas и структуру `review_result.md`. | Gate-слой, который проверяет artifacts перед продолжением pipeline. |
