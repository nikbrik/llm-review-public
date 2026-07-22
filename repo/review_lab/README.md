# Review Lab

`repo/review_lab/` stores deterministic review scenarios as ordinary files.
The lab generates a local target git repository under `.review-lab/` and creates
branch graphs there. Generated repositories and review artifacts are local only.

## Workflow

```bash
python3 repo/review_lab/review_lab.py list
python3 repo/review_lab/review_lab.py build --scenario android_kotlin --force

RUN=$(python3 repo/review_lab/review_lab.py prepare \
  --scenario android_kotlin \
  --case premium_inversion \
  --mode single)

# Run the LLM steps in the generated target repo, then evaluate the result:
python3 repo/review_lab/review_lab.py evaluate \
  --scenario android_kotlin \
  --case premium_inversion \
  --run-dir "$RUN"
```

Swift/iOS smoke uses the same workflow and intentionally has no
`.llm-review/platform`, so prepare exercises diff-based platform auto-detect:

```bash
python3 repo/review_lab/review_lab.py diagnose \
  --scenario ios_swift \
  --modes single \
  --tags smoke \
  --fast \
  --force-build
```

Use `--fast` when you only need prepared input and prompts without surrounding
context collection:

```bash
python3 repo/review_lab/review_lab.py matrix \
  --scenario android_kotlin \
  --modes single \
  --tags smoke \
  --fast
```

Run the deterministic matrix across all cases, modes, and base-selection
policies:

```bash
python3 repo/review_lab/review_lab.py diagnose \
  --scenario android_kotlin \
  --modes single \
  --base-policies explicit,auto \
  --fast \
  --force-build \
  --report .review-lab/diagnose_android_kotlin.json
```

`diagnose` treats prepare failures and diff-oracle failures as command
failures. Missing LLM findings are not failures in this deterministic pass.

Merge/base diagnostics:

```bash
RUN=$(python3 repo/review_lab/review_lab.py prepare \
  --scenario android_kotlin \
  --case merge_main_advanced_regression \
  --mode single \
  --fast)

python3 repo/review_lab/review_lab.py evaluate \
  --scenario android_kotlin \
  --case merge_main_advanced_regression \
  --run-dir "$RUN"
```

By default `prepare` passes the case `parent` as explicit `--base`, which is the
stable regression path. Use `--auto-base` only as a diagnostic for the review
script's own base detection; `diagnose --base-policies explicit,auto` runs both.

Project hierarchy diagnostics:

```bash
python3 repo/review_lab/review_lab.py diagnose \
  --scenario project_branch_hierarchy \
  --modes single \
  --base-policies explicit,auto \
  --fast \
  --force-build
```

The `project_branch_hierarchy` scenario models `master -> develop -> epic/* ->
feature/* | bugfix/* | tests/*`, including a feature branch that merges an
advanced `develop` before review.

## Model

- Scenario fixtures live in `scenarios/<id>/`.
- `scenario.json` defines base branch, generated branch graph, tags, commits,
  and oracle files.
- A case `start` is the branch used to create the git branch; `parent` is the
  review base passed to `git_review_prompt.py` unless `--auto-base` is used.
- `base/` is copied into the target repo and committed on `main`.
- `branches/<case>/<commit>/files/` overlays files for each case commit.
- `commits[]` entries use either `overlay` or `merge`; merge entries create
  `git merge --no-ff <source>` commits in the generated target repo.
- `review: false` cases are setup-only: build executes them, while list,
  matrix, diagnose, prepare, and evaluate skip/refuse them.
- `update_existing: true` continues an already-created branch instead of
  creating a new branch from `start`.
- `oracles/<case>.json` defines expected findings, forbidden false positives,
  and optional `expected_diff.include_paths` / `exclude_paths`.

The evaluator is intentionally a checklist, not a strict LLM-output parser. It
looks for case-specific regex evidence in `review_result.md` and JSONL artifacts,
checks `input/raw_diff.json` when `expected_diff` is present, then writes
`meta/review_lab_evaluation.md` and `.json` into the run directory.
