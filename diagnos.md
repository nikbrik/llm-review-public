# Диалог: проблема определения коммитов в git_review_prompt.py

## Контекст

Пользователь на ветке `feature/llm_review_broken_feature`. Запускает:

```bash
python3 llm_auto_review/git_review_prompt.py -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

Ожидает: 1 коммит — `[SCM-91368] llm review benchmark` (`c95bcaa4345`)

Получает: 3 коммита:
1. `cb70fbccfd6` — `[AUTOBUMP] with version name 4.21.0`
2. `aa277d14266` — `[SCM-91368][NOSEC] revert analytics limitation`
3. `c95bcaa4345` — `[SCM-91368] llm review benchmark` (целевой)

## Вопрос пользователя

> почему он ловит какие-то 3 коммита, хотя должен ловить 1?

## Ответ: скрипт работает корректно, проблема в определении родительской ветки

Скрипт **работает корректно**. Он собирает все non-merge коммиты от fork-point до HEAD. Проблема в том, что он не может автоматически определить, что родительская ветка — `epic/llm_review_benchmark`, а не `origin/release/4.20.0`.

---

## Полный разбор: как скрипт определяет коммиты

### Шаг 1. Определение базовой ветки

Функция `resolve_base_branch()` в `sources.py:735` без `--base` проходит по эвристикам в порядке приоритета:

| Приоритет | Эвристика | Функция | Результат |
|-----------|-----------|---------|-----------|
| 1 | `--base` override | — | не указан |
| 2 | `--fork-point` override | — | не указан |
| 3 | `@{upstream}` (tracking branch) | `_upstream_branch()` | не настроен |
| **4** | **Recent merge parent** | **`_find_recent_merge_parent_branch()`** | **`origin/release/4.20.0`** ✅ |
| 5 | Related ancestor by name | `_find_related_ancestor_branch()` | не дошли |
| 6 | Branch hierarchy | `_find_hierarchy_parent_branch()` | не дошли |
| 7 | Closest ancestor | `_find_closest_ancestor_branch()` | не дошли |
| ... | ... | ... | ... |

**Эвристика `recent_merge_parent_branch` (sources.py:381) срабатывает первой.** Она ищет ветку, которая была влита через последний first-parent merge-коммит. В твоём графе:

```
* c95bcaa4345 [SCM-91368] llm review benchmark
* aa277d14266 [SCM-91368][NOSEC] revert analytics limitation
* fdcde671f4a Merge release/4.20.0 to origin/develop   ← последний merge
* cb70fbccfd6 [AUTOBUMP] with version name 4.21.0
```

Последний merge-коммит — `fdcde671f4a Merge release/4.20.0 to origin/develop`. Скрипт смотрит, какие ветки указывают на второй parent этого merge-коммита, и находит `origin/release/4.20.0`.

**После этого скрипт останавливается** — он не доходит до эвристик, которые могли бы найти `epic/llm_review_benchmark`.

### Шаг 2. Fork-point

Fork-point = merge-base между `origin/release/4.20.0` и `HEAD`:

```bash
git merge-base HEAD origin/release/4.20.0
# → db99d0fbac12
```

### Шаг 3. Сбор коммитов

`ForkSource(fork_hash)` (sources.py:956) вызывает:

```python
git rev-list --first-parent --no-merges db99d0fbac12..HEAD
```

Результат — все non-merge коммиты на first-parent цепочке от fork-point до HEAD:

```
c95bcaa4345 [SCM-91368] llm review benchmark
aa277d14266 [SCM-91368][NOSEC] revert analytics limitation
cb70fbccfd6 [AUTOBUMP] with version name 4.21.0
```

---

## Почему не находится epic/llm_review_benchmark

### Эвристика по имени ветки

`_find_parent_by_branch_name` (sources.py:269) ищет родителя по паттерну `feature/foo_2 → feature/foo`:

```python
def _normalized_branch_stems(name: str) -> List[str]:
    stems: List[str] = []
    if name:
        stems.append(name)
        stripped = re.sub(r"_\d+$", "", name)  # убирает суффикс _N
        if stripped != name:
            stems.append(stripped)
    return list(dict.fromkeys(stems))
```

Для `feature/llm_review_broken_feature`:
- `stems = ['feature/llm_review_broken_feature']` (нет `_\d+$` суффикса)
- Ищет ветки, где `branch == stem` или `current_branch.startswith(f"{branch}_")`
- `epic/llm_review_benchmark` не подходит — другое имя и другой префикс (`epic/` vs `feature/`)

Результат: `_find_parent_by_branch_name` возвращает `None`.

### Эвристика по first-parent chain

`_find_parent_on_first_parent_chain` (sources.py:398) идёт по first-parent цепочке и ищет ветки, указывающие на те же коммиты. Но на коммит `aa277d14266` (revert analytics limitation) указывает `epic/llm_review_benchmark`, а на коммит `fdcde671f4a` (merge) — `origin/release/4.20.0`. Эвристика `_pick_related_parent_branch` пытается найти связанную ветку, но `epic/llm_review_benchmark` не связана с `feature/llm_review_broken_feature` по имени.

### Branch hierarchy

Встроенный `_DEFAULT_BRANCH_HIERARCHY` (sources.py:72):

```python
BranchHierarchyRule(
    branches=("feature/*", "bugfix/*", "tests/*"),
    parent_candidates=("develop",),
)
```

Для `feature/*` родитель — `develop`, а не `epic/*`. Кастомного `.llm-review/branch_hierarchy.json` в проекте нет.

---

## Проверка: что даёт epic/llm_review_benchmark как base

```bash
git merge-base HEAD epic/llm_review_benchmark
# → aa277d14266 (revert analytics limitation)

git log --oneline --first-parent --no-merges aa277d14266..HEAD
# → c95bcaa4345 [SCM-91368] llm review benchmark  (только 1 коммит!)
```

Fork-point = `aa277d14266` — это как раз `revert analytics limitation`, который является частью эпика. Diff от этой точки даёт только целевой коммит.

---

## Полный граф коммитов (first-parent)

```
* c95bcaa4345 [SCM-91368] llm review benchmark   ← ТВОЙ коммит
* aa277d14266 [SCM-91368][NOSEC] revert analytics limitation  ← коммит из эпика
* fdcde671f4a Merge release/4.20.0 to origin/develop
* cb70fbccfd6 [AUTOBUMP] with version name 4.21.0  ← autobump
| * db99d0fbac1 [AUTOBUMP] with version code 400000027  ← fork-point с origin/release/4.20.0
|/  
* d2744a8c658 [Autocommit] [Baseline Profiles] Обновлен startup-prof.txt для release
* 5e1af4bfc9d [Autocommit] [Baseline Profiles] Обновлен baseline-prof.txt для release
```

---

## Корневая причина

Скрипт **работает корректно**, но:

1. **Эвристика `recent_merge_parent_branch` находит `origin/release/4.20.0`** и останавливается раньше, чем доходит до поиска по имени ветки или branch hierarchy
2. **Нет эвристики, которая связывает `feature/X` с `epic/X`** по общему ключевому слову (например, `llm_review_benchmark`)
3. **Нет кастомного `branch_hierarchy.json`**, который бы задал правило `feature/* → epic/*`
4. **Имена веток не связаны через паттерн `_N` суффикса**: `feature/llm_review_broken_feature` vs `epic/llm_review_benchmark` — разные имена

---

## Решение для пользователя

```bash
python3 llm_auto_review/git_review_prompt.py --base epic/llm_review_benchmark -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

Или, если хочешь явно указать только свой коммит:

```bash
python3 llm_auto_review/git_review_prompt.py -c c95bcaa4345 -o "artifacts/review_$(date +%Y%m%d_%H%M%S)/"
```

---

## Предложенные улучшения для скрипта

### 1. Эвристика по ключевому слову

Если ветка называется `feature/<keyword>_<suffix>`, искать `epic/<keyword>` как родителя. Например:
- `feature/llm_review_broken_feature` → ищем `epic/llm_review_*`
- Находим `epic/llm_review_benchmark`

### 2. Кастомный branch_hierarchy.json

```json
{
  "default_bases": ["develop", "master", "main"],
  "parents": [
    {"branches": ["feature/*"], "parent_candidates": ["epic/*"]},
    {"branches": ["develop"], "parent_candidates": ["master"]}
  ]
}
```

Но нужен glob-to-glob матчинг, т.к. `epic/*` — это не конкретная ветка.

### 3. Приоритет эвристик

Возможно, поиск по имени ветки (`_find_related_ancestor_branch`) должен быть выше, чем `recent_merge_parent_branch`. Но это может сломать другие сценарии.

### 4. Поиск общего ключевого слова в имени

Альтернатива: если ветка `feature/llm_review_broken_feature`, извлечь ключевое слово `llm_review` и искать среди `epic/*` ветки, содержащие это слово.

---

## Дополнительные проверки, сделанные в ходе диагностики

### Какие ветки существуют

```bash
git branch -a --contains db99d0fbac12
# → develop, epic/SCM-91365_llm_review_benchmark, epic/llm_review_benchmark,
#   feature/SCM-91368_llm_review_benchmark_broken_feature_2,
#   * feature/llm_review_broken_feature,
#   remotes/origin/develop, remotes/origin/release/4.20.0,
#   remotes/origin/tech/SCM-95774_autobenchmark_test
```

### Что показывает _find_parent_by_branch_name

```python
_normalized_branch_stems('feature/llm_review_broken_feature')
# → ['feature/llm_review_broken_feature']

_find_parent_by_branch_name('feature/llm_review_broken_feature')
# → None
```

### Что показывает _find_related_ancestor_branch

```python
_find_related_ancestor_branch('feature/llm_review_broken_feature')
# → parent=None, count=None
```

### Полный список локальных веток

В проекте ~300+ веток. Полный список см. в `git for-each-ref --format='%(refname:short)' refs/heads/`.

я не понимаю блять, почему так сложно просто получить изменения по текущей ветке по отношению к ветке, от которой отпочковались за исключением мержей из нее?