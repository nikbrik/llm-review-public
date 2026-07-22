# Platform rules (подключаемые пресеты)

Один механизм для **любого стека**: Android (default), iOS, Kotlin Multiplatform (KMP), полная подмена в проекте.

## Порядок разрешения `platform_rules.md`

1. **`.llm-review/fragments/platform_rules.md`** в git-проекте — полная замена (любой текст).
2. **`.llm-review/platform`** — одна строка: `android`, `ios`, `kotlin` (`kotlin` = android preset). Для KMP обычно достаточно `android` или `ios` на шаге architecture; grep-контекст поддерживает оба source set сразу.
3. Bundle **`prompt_templates/fragments/platforms/{id}.md`**.
4. Fallback: **`platforms/default.md`** (Android/Kotlin).

## Быстрый старт Android (по умолчанию)

Скопируйте [.llm-review.example/](../../../.llm-review.example/) в корень app-репозитория или создайте минимум:

```text
.llm-review/
  platform          # одна строка: android
```

Preset: `platforms/default.md` (Clean Architecture, Compose, coroutines).  
Опционально: `fragments/platform_rules.md` — полная подмена (см. `platform_rules.md.example` в example).

## Быстрый старт iOS

```text
.llm-review/
  platform          # одна строка: ios
```

Single preset подставит `platforms/ios.md` при запросе `platform_rules.md`.

## Полная подмена (любой проект)

```text
.llm-review/
  fragments/
    platform_rules.md   # ваши правила целиком
```

## Пример

Скопируйте из `.llm-review.example/` в корень репозитория.

## Bug patterns overlay

Виртуальный фрагмент `bug_patterns.md` подставляется по тому же `platform` id, что и architecture preset:

| `.llm-review/platform` | Bundle fragment |
|------------------------|-----------------|
| `android`, `kotlin` (default) | `fragments/bug_patterns_kotlin.md` |
| `ios` | `fragments/bug_patterns_ios.md` |

Порядок разрешения:

1. **`.llm-review/fragments/bug_patterns.md`** — полная подмена каталога
2. **`.llm-review/fragments/bug_patterns_kotlin.md`** или **`bug_patterns_ios.md`** — per-platform overlay
3. Bundle preset по `platform`

Single intellect fragments используют `{{FRAGMENT:bug_patterns.md}}`. Finding по паттерну нужен только с evidence из diff/context.

## Где используется

- `prompt_templates/fragments/single_intellect_core.md` → `{{FRAGMENT:bug_patterns.md}}`
- `prompt_templates/fragments/platform_rules.md` / `platforms/{id}.md` → platform-specific review rules
- Рендер preset ищет `.llm-review/` от cwd вверх
- **Surrounding context**: `llm_git_utils/context/grep.py` при сборе single prompt:
  - **Swift/UIKit** — пропуск Apple SDK, типы из `let`/`func`/`extension`, `import struct Foo`;
  - **KMP** — `expect`/`actual`/`typealias`, приоритет `commonMain` над `androidMain`/`iosMain` при нескольких совпадениях grep (изменения в `iosMain` подтягивают expect из common).

Детали алгоритма: [review_input_contract.md](review_input_contract.md) § `surrounding_context.md`.

### KMP (Kotlin Multiplatform)

Типичная структура: `shared/src/commonMain/kotlin/…`, `androidMain`, `iosMain`. Setup не требует отдельного `platform: kmp` — эвристики путей и деклараций работают для любого diff в KMP-модуле. При ревью `actual` в `iosMain` в surrounding context попадёт связанный `expect` из `commonMain`, если символ найден в репозитории.

Исходные фрагменты `kotlin_rules.md` и `android_architecture_rules.md` остаются в bundle; их содержимое собрано в [.llm-review.example/fragments/platform_rules.md.example](../../../.llm-review.example/fragments/platform_rules.md.example) для копирования в app-репо. Single-пресеты берутся из `llm_auto_review/prompt_templates/*.md`; см. [single_review_android.md.example](../../../.llm-review.example/fragments/single_review_android.md.example).
