# Structured diff contract

## Research summary

| Source | Takeaway |
|--------|----------|
| [Anthropic diff-review template](https://github.com/anthropics/claude-plugins-official/blob/b664e152/plugins/playground/skills/playground/templates/diff-review.md) | Parse unified diff into `{ file, hunks[], lines[] }` with `type: context \| addition \| deletion`. |
| [DEV — structured output at git diff level](https://dev.to/diffsense/using-llms-to-do-security-analysis-at-the-git-diff-level-what-works-what-doesnt-and-why-2a14) | JSON at diff layer reduces noise and enables automation. |
| [Medium — Precision Dissection of Git Diffs for LLM](https://medium.com/@yehezkieldio/precision-dissection-of-git-diffs-for-llm-consumption-7ce5d2ca5d47) | Raw git diff is a poor token fit; semantic boundaries matter. |
| [Review Board File Diff API](https://www.reviewboard.org/docs/manual/latest/webapi/2.0/resources/file-diff/) | Reference for file status and line-level insert/delete fields. |
| [RFC 6902 JSON Patch](https://datatracker.ietf.org/doc/html/rfc6902) | Patch ops duplicate hunk+line model; not adopted for v1. |

## Decision

1. **Primary format:** compact JSON block inside single prompt (`04_diff.md` or monolithic `prompt.md`) with `schema_version: "1"`; no pretty-print indentation by default.
2. **Line types:** `added`, `removed`, `context` (lowercase English only in JSON/XML).
3. **File statuses:** `added`, `modified`, `deleted`, `renamed`, `copied` (mapped from internal `ADDED`/`MODIFIED`/…).
4. **JSON Patch:** rejected for v1 — hunks+lines match our parser and mapper mental model.
5. **XML:** optional via `--diff-format xml`; same fields as JSON (higher token cost).
6. **Production:** `--diff-format json` (default) — structured JSON в `04_diff.md` (single). `--diff-format markdown` — прежний Markdown с метками ДОБАВЛЕНО/УДАЛЕНО. Single-пресеты и фрагменты описывают JSON; см. `fragments/structured_diff_reader.md`.

## Artifact layout

```text
artifacts/review_<ts>/
  04_diff.md             # split mode
  prompt.md              # monolithic mode
```

## Field reference

See `llm_git_utils.git.diff_format.build_structured_diff()`.
