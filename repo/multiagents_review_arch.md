# Тотальный гайд для DeepSeek 4 Flash Low: как переделать текущую review-систему в мультиагентную через OpenCode

> **Статус:** миграция завершена. Актуальное использование — [repo/target_docs/docs/user_guide.md](target_docs/docs/user_guide.md) и `.opencode/skills/review-flow/SKILL.md`. Каталог `repo/docs/` (discovery/migration) удалён.

Этот документ — пошаговая инструкция для слабой LLM-модели с доступом к файловой системе и `webfetch`. Цель — **самостоятельно найти текущий скрипт review, найти шаблоны промптов, спроектировать файловую оркестрацию, модифицировать код под мультиагентную архитектуру и внедрить внешние prompt templates по ключам**. Такая декомпозиция на шаги, отдельные шаблоны и строгие output contracts соответствует best practices prompt chaining, structured outputs, decomposition, self-critique и verification-oriented prompting из гайда по prompting techniques.

## Цель

Нужно преобразовать существующую систему вида **«один скрипт + один большой prompt template»** в систему вида:

```text
mapper → logic_reviewer + architecture_reviewer → prosecutor → defender → judge
```

При этом:
- только `mapper` читает большой входной diff;
- агенты обмениваются данными **только через файлы**;
- шаблоны промптов лежат отдельно в `.md` файлах;
- скрипт подставляет шаблон по ключу;
- финальный вывод остаётся в `review_result.md`;
- архитектура должна быть достаточно простой, чтобы её реально поддерживать и расширять.

## Главные принципы

1. **Не ломай рабочую систему сразу.** Сначала найди текущий скрипт и пойми существующий flow, потом вноси изменения поэтапно.
2. **Меняй архитектуру итеративно.** Сначала вынеси шаблоны и конфиг, потом добавь файловые артефакты, потом — агентов, потом — оркестрацию.
3. **Все промежуточные данные должны храниться в файлах.** Не держи состояние только в памяти процесса.
4. **Каждый агент должен иметь узкую роль и жёсткий output contract.** Это повышает устойчивость слабой модели и упрощает downstream-обработку.
5. **Если семантика проекта неочевидна — сначала исследуй репозиторий, а не придумывай.**

---

## Финальная целевая архитектура

### Пайплайн

```text
raw diff + context
   ↓
mapper
   ↓
artifacts/units_detailed.jsonl
artifacts/crosslinks.json
artifacts/review_scope.md
   ↓
logic_reviewer + architecture_reviewer
   ↓
artifacts/findings_logic.jsonl
artifacts/findings_arch.jsonl
   ↓
prosecutor
   ↓
artifacts/prosecution_cases.jsonl
   ↓
defender
   ↓
artifacts/defense_cases.jsonl
   ↓
judge
   ↓
review_result.md
```

### Почему именно так

Такой подход сочетает decomposition, prompt chaining, structured output и verification. Один агент платит цену за длинный контекст, а остальные работают по сжатым и изолированным артефактам, что особенно важно для слабой LLM и больших diff-файлов.

---

# Часть 1. Что ты должна сделать в репозитории

## Шаг 1. Найти текущую систему review

Сначала найди:
- основной скрипт, который запускает review;
- все `.md` шаблоны, связанные с review;
- код, где template загружается и подставляется;
- код, где формируется итоговый prompt;
- код, где пишется `review_result.md`;
- код, где вызывается LLM или CLI для запуска модели.

### Что искать

Ищи по таким ключам:
- `review_result.md`
- `git_review_prompt`
- `prompt template`
- `load template`
- `!!! 01_`
- `KEY_REVIEWER_ROLE`
- `OUTPUT_FORMAT`
- `diff`
- `surrounding context`
- `prompt`
- `review`

### Что зафиксировать

Создай файл:

`docs/multiagent_migration/repo_discovery.md`

И запиши туда:
- какие файлы найдены;
- какой файл является entry point;
- где и как шаблон подгружается;
- как сейчас выглядит pipeline;
- какие места кода надо менять.

### Правило

Пока discovery не завершён, **не начинай менять код**.

---

## Шаг 2. Построить карту существующей архитектуры

После discovery опиши текущее поведение системы.

Создай файл:

`docs/multiagent_migration/current_architecture.md`

В нём укажи:
- какой вход принимает текущий скрипт;
- как собирается текущий prompt;
- какие placeholders/keys есть в шаблоне;
- какой файл пишет результат;
- где сейчас жёстко зашита логика, которую нужно будет вынести в config/templates.

### Нужно явно ответить на вопросы

1. Шаблон один или их несколько?
2. Есть ли сейчас замена `!!! 01_...` ключей на текстовые блоки?
3. Можно ли уже сейчас переключать шаблон через путь/имя?
4. Есть ли abstraction для шага review или всё зашито в одном месте?
5. Как сейчас создаётся markdown-результат?

---

## Шаг 3. Спроектировать новую файловую структуру

Создай план новой структуры. Она должна быть простой и стабильной.

Рекомендуемая структура:

```text
review_system/
  scripts/
    run_review.py
    orchestrate_review.py
    agents/
      run_mapper.py
      run_logic_reviewer.py
      run_architecture_reviewer.py
      run_prosecutor.py
      run_defender.py
      run_judge.py
  prompts/
    agents/
      mapper.md
      logic_reviewer.md
      architecture_reviewer.md
      prosecutor.md
      defender.md
      judge.md
    fragments/
      restrictions_common.md
      android_architecture_rules.md
      kotlin_rules.md
      output_contracts.md
  schemas/
    units_detailed.schema.json
    findings.schema.json
    cases.schema.json
  artifacts/
    .gitkeep
  docs/
    multiagent_migration/
      repo_discovery.md
      current_architecture.md
      target_architecture.md
```

Если текущий проект уже имеет похожую структуру — адаптируй, а не ломай всё ради этой схемы.

### Создай файл

`docs/multiagent_migration/target_architecture.md`

И опиши в нём:
- новые директории;
- ответственность каждого файла;
- жизненный цикл артефактов;
- кто какие файлы читает и пишет.

---

# Часть 2. Как должна работать файловая оркестрация

Файловый обмен обязателен. Это не опция.

## Принцип

Каждый агент:
- читает входные файлы из заранее известных путей;
- пишет результат в заранее известный путь;
- не передаёт данные через память между процессами;
- не полагается на внутреннее состояние прошлого запуска.

## Базовая директория артефактов

Используй отдельную директорию на каждый запуск, например:

```text
artifacts/review_<timestamp>/
```

Пример:

```text
artifacts/review_2026_05_20_1930/
```

Внутри:

```text
input/
  raw_diff.md
  surrounding_context.md
  pr_description.md

mapper/
  units_detailed.jsonl
  crosslinks.json
  review_scope.md

logic/
  findings_logic.jsonl

architecture/
  findings_arch.jsonl

prosecutor/
  prosecution_cases.jsonl

defender/
  defense_cases.jsonl

judge/
  review_result.md

logs/
  mapper.log
  logic.log
  architecture.log
  prosecutor.log
  defender.log
  judge.log

meta/
  run_config.json
  step_status.json
```

## Почему так

Это даёт:
- воспроизводимость;
- дебаг;
- возможность перезапускать отдельный шаг;
- независимость агентов друг от друга;
- понятный контракт между шагами.

---

# Часть 3. Контракты данных между агентами

Слабая LLM часто ошибается, если формат не зафиксирован. Поэтому каждый агент должен писать **не просто текст**, а файл с предсказуемой структурой.

## 1. `units_detailed.jsonl`

Формат: один JSON-объект на строку.

Поля:
- `unit_id`
- `file`
- `lines_old`
- `lines_new`
- `kind`
- `intent`
- `old_behavior`
- `new_behavior`
- `expectations`
- `intent_gap`
- `risk_tags`
- `snippet`

Пример:

```json
{"unit_id":"U-001","file":"PremiumRouter.kt","lines_old":"10-20","lines_new":"10-23","kind":"logic","intent":"переключить premium-flow на новый сценарий","old_behavior":"при premium открывался content","new_behavior":"при premium вызывается paywall","expectations":["premium user должен получить content","non-premium user должен получить paywall"],"intent_gap":"новая ветка выглядит инвертированной относительно названия и старого поведения","risk_tags":["access","if_else","feature_flag"],"snippet":"if (isPremium) { showPaywall() } else { openPremiumContent() }"}
```

## 2. `findings_logic.jsonl` и `findings_arch.jsonl`

Поля:
- `finding_id`
- `unit_id`
- `agent`
- `title`
- `severity`
- `confidence`
- `expectation_broken`
- `mechanism`
- `evidence`
- `status`

## 3. `prosecution_cases.jsonl`

Поля:
- `finding_id`
- `position`
- `argument`
- `scenario`
- `why_bug`
- `updated_severity`
- `updated_confidence`

Где `position = "prosecution"`.

## 4. `defense_cases.jsonl`

Поля:
- `finding_id`
- `position`
- `argument`
- `alternative_explanation`
- `why_not_bug`
- `recommended_verdict`

Где `position = "defense"`.

## 5. `review_result.md`

Пишется только `judge`-агентом.

Структура:
- `## Обзор изменений`
- `## Ожидания после изменений`
- `## Внутренний спор по кандидатам`
- `## Найденные баги и проблемы`
- `## Резюме`
- `## ПОДОЗРЕНИЯ`

Эта структура согласуется с уже улучшенным review template и verification-блоком.

---

# Часть 4. Какие изменения внести в скрипт

## Цель изменений

Скрипт должен перестать быть «генератором одного prompt-а» и стать **оркестратором пайплайна**.

## Нужно сделать 4 крупных изменения

### Изменение A — Вынести prompt templates во внешние файлы

Сейчас шаблон уже лежит отдельно в `.md`, и это хорошо. Нужно довести это до полной системы external templates:
- один файл = один агент;
- шаблон загружается по ключу;
- общие фрагменты можно переиспользовать как include или простую строковую подстановку.

### Изменение B — Ввести шаги пайплайна

Нужна явная модель шага:
- имя шага;
- входные файлы;
- prompt key;
- output file;
- модель;
- post-processing/validation.

### Изменение C — Добавить файловую оркестрацию

Скрипт должен:
- создать run directory;
- разложить input-файлы;
- запускать агентов по шагам;
- проверять наличие output-файла после каждого шага;
- логировать ошибки;
- уметь продолжить с упавшего шага.

### Изменение D — Добавить routing prompt-by-key

Пример ключей:
- `mapper`
- `logic_reviewer`
- `architecture_reviewer`
- `prosecutor`
- `defender`
- `judge`

Скрипт должен уметь делать:

```python
prompt = prompt_registry.load("mapper")
```

вместо жёстко зашитого одного template.

---

# Часть 5. Как именно менять код

## 1. Сначала найди entry point

Найди основной файл запуска. Это может быть:
- `main.py`
- `review.py`
- `run_review.py`
- shell script
- opencode config + обёртка

В discovery-файле зафиксируй его путь.

## 2. Не переписывай всё за один раз

Сделай миграцию по этапам.

### Этап 1 — Prompt registry

Создай модуль наподобие:

```python
class PromptRegistry:
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)

    def load(self, key: str) -> str:
        mapping = {
            "mapper": "prompts/agents/mapper.md",
            "logic_reviewer": "prompts/agents/logic_reviewer.md",
            "architecture_reviewer": "prompts/agents/architecture_reviewer.md",
            "prosecutor": "prompts/agents/prosecutor.md",
            "defender": "prompts/agents/defender.md",
            "judge": "prompts/agents/judge.md",
        }
        path = self.base_dir / mapping[key]
        return path.read_text(encoding="utf-8")
```

Если в проекте уже есть аналогичный loader — расширь его, не создавай дубликат.

### Этап 2 — Template rendering

Добавь безопасную подстановку переменных в шаблоны.

Пример переменных:
- `{{RAW_DIFF_PATH}}`
- `{{UNITS_PATH}}`
- `{{REVIEW_SCOPE_PATH}}`
- `{{FINDINGS_LOGIC_PATH}}`
- `{{FINDINGS_ARCH_PATH}}`
- `{{OUTPUT_PATH}}`

Используй простой deterministic render. Не делай сложный DSL без необходимости.

### Этап 3 — Step abstraction

Создай модель шага:

```python
@dataclass
class ReviewStep:
    name: str
    prompt_key: str
    input_files: list[str]
    output_files: list[str]
    model: str
    depends_on: list[str]
```

### Этап 4 — Orchestrator

Создай оркестратор, который:
- создаёт run dir;
- проверяет входы;
- рендерит prompt;
- запускает модель;
- проверяет outputs;
- отмечает статус шага.

### Этап 5 — Parallel reviewers

Если текущая инфраструктура позволяет, `logic_reviewer` и `architecture_reviewer` запускай параллельно. Если нет — сначала сделай последовательный режим, но архитектурно заложи возможность параллельного запуска.

Важно: сначала **правильность**, потом параллельность.

---

# Часть 6. Как сделать opencode-оркестрацию

Если OpenCode используется как CLI/runner, то каждый агент должен запускаться отдельной командой с понятными путями входа и выхода.

## Рекомендуемый способ

### Вариант A — один Python orchestrator вызывает OpenCode CLI

Например:

```bash
opencode run --model deepseek-4-flash-low --prompt-file rendered_mapper_prompt.md
```

Затем аналогично для остальных шагов.

Это лучший путь, если текущий проект уже умеет вызывать модель из скрипта.

### Вариант B — shell orchestration

Если текущая система shell-first, можно сделать bash/pwsh orchestration, но лучше всё равно иметь Python-модуль для validation и path management.

## Что должно быть у каждого agent-runner

Например, `run_mapper.py` должен:
- принять `--run-dir`
- знать пути input/output
- загрузить template `mapper`
- подставить пути
- вызвать модель
- проверить, что `units_detailed.jsonl` создан
- вернуть non-zero exit code, если шаг неуспешен

То же для каждого шага.

---

# Часть 7. Промпты: как их организовать

## Общая идея

Не держи один гигантский шаблон на всё. У каждого агента должен быть свой шаблон. Это соответствует decomposition и reusable prompt pattern composition.

## Набор шаблонов

Обязательные файлы:
- `prompts/agents/mapper.md`
- `prompts/agents/logic_reviewer.md`
- `prompts/agents/architecture_reviewer.md`
- `prompts/agents/prosecutor.md`
- `prompts/agents/defender.md`
- `prompts/agents/judge.md`

## Общие фрагменты

Вынеси отдельно:
- общие запреты;
- Android/Kotlin framework rules;
- JSONL output contract;
- naming conventions output files;
- правила не придумывать код;
- правила файлового IO.

Если include-механизм сложно сделать надёжно — на первом этапе просто дублируй общие куски. Для слабой LLM надёжность важнее elegance.

---

# Часть 8. Что должно быть в каждом prompt template

## 1. `mapper.md`

Обязательно должно быть:
- роль: semantic mapper большого PR;
- задача: разбить diff на logical units;
- восстановить old/new behavior;
- сформулировать intent и expectations;
- отметить intent_gap;
- записать output строго в `units_detailed.jsonl`, `crosslinks.json`, `review_scope.md`;
- запрет писать финальное ревью.

## 2. `logic_reviewer.md`

Должно быть:
- анализ только логики, условий, feature flags, access, navigation;
- использовать expectations из mapper;
- писать только кандидатов;
- не финализировать вердикт.

## 3. `architecture_reviewer.md`

Должно быть:
- Android architecture, Kotlin, Flow, Coroutines, Compose, DI;
- искать misuse framework и нарушение слоёв;
- не проверять логику доступа, если она не влияет на архитектуру напрямую.

## 4. `prosecutor.md`

Должно быть:
- получить findings;
- для каждого strongest candidate доказать, что это баг;
- не искать новые баги;
- output только в `prosecution_cases.jsonl`.

## 5. `defender.md`

Должно быть:
- атаковать вывод `prosecutor` и findings;
- искать альтернативные объяснения;
- переводить слабые замечания в `manual/rejected` recommendation.

## 6. `judge.md`

Должно быть:
- сравнить prosecution и defense;
- вынести финальный verdict;
- сделать markdown в нужной структуре;
- подтверждённые баги отдельно, подозрения отдельно.

---

# Часть 9. Как DeepSeek должна работать пошагово

Ниже — правильный алгоритм работы. Следуй ему строго.

## Фаза A — Исследование репозитория

1. Найди entry point.
2. Найди текущие review templates.
3. Найди prompt loading code.
4. Найди output generation.
5. Запиши discovery-документ.

**Ничего не меняй до завершения discovery.**

## Фаза B — Проектирование

1. Опиши текущую архитектуру.
2. Опиши target architecture.
3. Спроектируй file contracts.
4. Спроектируй prompt keys.

Создай:
- `docs/multiagent_migration/target_architecture.md`

## Фаза C — Инфраструктура шаблонов

1. Создай директорию prompt templates.
2. Вынеси существующий шаблон в отдельные agent-templates.
3. Создай prompt registry.
4. Добавь рендеринг переменных.

## Фаза D — Оркестрация

1. Создай run directory management.
2. Создай ReviewStep abstraction.
3. Реализуй orchestrator.
4. Реализуй запуск каждого шага.
5. Добавь status/log files.

## Фаза E — Prompt integration

1. Добавь `mapper.md`
2. Добавь `logic_reviewer.md`
3. Добавь `architecture_reviewer.md`
4. Добавь `prosecutor.md`
5. Добавь `defender.md`
6. Добавь `judge.md`

## Фаза F — Валидация

1. Проверь, что каждый шаг читает нужные файлы.
2. Проверь, что каждый шаг пишет выходной файл.
3. Проверь, что output contracts соблюдаются.
4. Проверь, что пайплайн можно перезапустить с середины.
5. Проверь, что старый single-agent flow при необходимости ещё доступен как fallback.

---

# Часть 10. Минимальные требования к качеству изменений

Изменения считаются хорошими, если:
- найден и задокументирован current flow;
- добавлена файловая оркестрация;
- агенты общаются только через файлы;
- prompt templates лежат отдельно и грузятся по ключу;
- `mapper` единственный читает большой diff;
- `review_result.md` формируется через `judge`;
- код не стал хрупким и не потерял возможность локального дебага.

Изменения считаются плохими, если:
- несколько агентов читают весь diff без нужды;
- output formats плавают от запуска к запуску;
- prompt templates жёстко зашиты в коде;
- нет run directory;
- нет проверки наличия output files;
- pipeline нельзя восстановить после падения шага.

---

# Часть 11. Чего НЕ делать

- Не переписывай весь проект, если достаточно точечной миграции.
- Не вводи слишком сложный DSL для шаблонов.
- Не делай in-memory orchestration без файлов.
- Не заставляй `judge` перечитывать весь diff.
- Не смешивай генерацию findings и финальный markdown в одном агенте.
- Не плодите лишних specialists beyond logic + architecture.
- Не делай слишком умную магию с autodiscovery prompt keys, если можно использовать явный mapping.

---

# Часть 12. Что нужно создать или изменить

## Обязательно создать

- `docs/multiagent_migration/repo_discovery.md`
- `docs/multiagent_migration/current_architecture.md`
- `docs/multiagent_migration/target_architecture.md`
- `prompts/agents/mapper.md`
- `prompts/agents/logic_reviewer.md`
- `prompts/agents/architecture_reviewer.md`
- `prompts/agents/prosecutor.md`
- `prompts/agents/defender.md`
- `prompts/agents/judge.md`
- prompt registry / loader module
- orchestrator module
- run directory management

## Обязательно модифицировать

- текущий review script entry point;
- template loading logic;
- output writing logic;
- CLI/API вызов модели;
- конфиг путей и ключей шаблонов.

---

# Часть 13. Рекомендуемый порядок коммитов / изменений

1. `docs: add discovery and migration docs`
2. `refactor: introduce prompt registry and external agent templates`
3. `refactor: add run directory and artifact contracts`
4. `feat: add mapper agent flow`
5. `feat: add logic and architecture reviewers`
6. `feat: add prosecutor defender judge flow`
7. `feat: add orchestrator and resume support`
8. `test: validate file-based pipeline end-to-end`

Такой порядок уменьшает риск сломать working flow и упрощает проверку прогресса.

---

# Часть 14. Финальная инструкция DeepSeek

Ниже — краткая директива, которой нужно следовать при работе.

## Директива

1. Сначала исследуй репозиторий и задокументируй текущую систему.
2. Не меняй код, пока не описана current architecture и target architecture.
3. После проектирования внедряй изменения по этапам.
4. Каждый агент должен иметь:
   - отдельный prompt template,
   - фиксированные input files,
   - фиксированные output files.
5. Все данные между агентами передавай только через файлы.
6. Используй простые, явные и проверяемые решения.
7. После каждого этапа проверяй, что система не сломана.
8. Если в репозитории уже есть полезная абстракция, расширяй её, а не дублируй.
9. Не придумывай структуру проекта, если её можно вывести из реального кода репозитория.
10. Финальная цель — рабочая, поддерживаемая, файлово-оркестрируемая мультиагентная review-система под OpenCode.
