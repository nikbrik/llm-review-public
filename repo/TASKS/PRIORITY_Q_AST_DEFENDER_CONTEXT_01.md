# PRIORITY Q — AST/local-scope defender context

**Статус:** planned / R&D (не сейчас)  
**Дата:** 2026-05-30  
**Источник:** обсуждение counter-evidence для single-mode defender; grep-only prototype был откатан

---

## Проблема

Идея `defender_context/counter-evidence` полезна как guard против риторического
`dismissed`: Адвокат не должен отклонять finding без конкретной цитаты.

Но grep-only collector слаб как источник контрдоказательств:

- извлекает символы из текста finding и запускает regex search;
- плохо работает, если домен не похож на access/navigation/flag naming;
- может найти шумные совпадения без связи с реальным control flow;
- создаёт ложное ощущение качества, если назвать это полноценным defender context.

Вывод: grep-only можно оставить максимум как fallback, но не как core algorithm.

---

## Цель

Спроектировать и реализовать настоящий `defender_context` на основе кода вокруг
candidate location:

```text
phase3 finding: file + line
→ найти enclosing scope
→ собрать local code slice
→ извлечь реальные identifiers/literals/calls
→ собрать definitions/usages/callers/callees
→ отдать Defender проверяемые file:line quotes
```

Главная идея: искать не слова из описания finding, а кодовую область, где finding
возник, и связанные с ней определения/использования.

---

## Требования к v1

### Input

- `finding_id`
- `file`
- `line`
- `title`
- `expectation_broken`
- `mechanism`
- optional `symbols`

### Output

Machine-readable artifact, одна запись на finding:

```json
{
  "finding_id": "F1",
  "candidate_location": {
    "file": "src/Foo.kt",
    "line": 42,
    "enclosing_symbol": "calculateTotal"
  },
  "local_context": [],
  "definitions": [],
  "usages": [],
  "callers": [],
  "callees": [],
  "related_literals": [],
  "fallback_search": [],
  "gaps": []
}
```

Каждый evidence item должен иметь:

- `kind`
- `file`
- `line`
- `quote`
- `note`

---

## Алгоритм-кандидат

1. **Resolve location**
   - открыть `candidate.file`;
   - найти строку `candidate.line`;
   - определить enclosing function/method/class через AST, если доступен;
   - fallback: bounded text window вокруг строки.

2. **Local slice first**
   - собрать 20-80 строк вокруг enclosing scope или минимального блока;
   - включить условия, assignments, returns, calls, branch bodies;
   - не искать весь repo, пока local slice не собран.

3. **AST identifiers**
   - извлечь реальные identifiers из local slice:
     - variables/properties;
     - called functions;
     - types/classes;
     - enum cases/constants;
     - string literals, если они участвуют в branch/compare/routing.

4. **Definitions/usages**
   - для выбранных identifiers найти:
     - declaration/definition;
     - usages in same file/scope;
     - related callers/callees, если есть лёгкий индекс;
   - paths фильтровать как context search: tests/generated/mocks/secrets исключены.

5. **Evidence quality**
   - `dismissed` разрешать только по конкретному `file:line + quote`;
   - quote должна быть из `local_context`, `definitions`, `usages`, `callers`, `callees`;
   - если есть только `gaps` или weak fallback, verdict должен быть `needs_more_info`, не `dismissed`.

6. **Fallback**
   - regex search допустим только после AST/local slice;
   - результаты fallback маркировать отдельно как weaker evidence;
   - semantic search/embeddings, если появятся, тоже marked weak и не должны сами по себе разрешать `dismissed`.

---

## Non-goals

- Не возвращать grep-only collector как production feature.
- Не делать embeddings/semantic search основным источником контрдоказательств.
- Не требовать LLM запускать raw `git`, `grep`, `rg` или читать `.git`.
- Не вводить production gate до появления качественного local-scope evidence.

---

## Архитектурные варианты

### Вариант A — tree-sitter first

Использовать существующую линию optional tree-sitter context engine:

- хорошо для Kotlin/Swift/JS при наличии parser-а;
- проще собрать enclosing scope и identifiers;
- нужен graceful fallback без parser-а.

### Вариант B — lightweight parser per language

Регулярные/лексические эвристики для scope + identifiers:

- меньше зависимостей;
- хуже на сложном синтаксисе;
- может быть acceptable MVP, если clearly marked as heuristic.

### Вариант C — LSP/index later

Call graph и precise references через language server или статический индекс:

- лучшее качество;
- дороже по setup и переносимости;
- не v1.

---

## Тест-план

- Candidate в середине method → collector находит enclosing scope.
- Local branch quote попадает в `local_context` с правильным `file:line`.
- Assignment + downstream USE попадают как separate evidence.
- Definition of called function попадает в `definitions`.
- Same-file usages попадают в `usages`.
- test/generated/sensitive paths исключаются.
- No parser available → graceful fallback with `gaps`, review не падает.
- `dismissed` без quote из strong evidence не проходит validator.
- `dismissed` по fallback-only/semantic-only evidence не проходит без явного manual override.

---

## Критерии готовности

- [ ] Спецификация artifact утверждена.
- [ ] MVP collector собирает local scope по `file:line`.
- [ ] Есть at least Kotlin + generic fallback.
- [ ] Validator различает strong evidence и weak fallback.
- [ ] Prompt flow требует прочитать defender context, но не обещает больше, чем collector реально делает.
- [ ] Лабораторный сценарий покрывает false positive, который grep-only не мог честно снять.

