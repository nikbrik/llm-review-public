---
name: deep-thinking
description: >
  Activate when the user asks for thorough analysis, architecture decisions,
  complex feature implementation, or any task where shallow work is unacceptable.
  Forces the agent to reason through options, self-verify, and produce a detailed
  execution report. Works with Roo Code, Cline, KiloCode, and OpenCode.
license: MIT
compatibility: roo-code, cline, kilocode, opencode
metadata:
  version: "1.2"
  author: "project"
  models: "minimax-m2.5, deepseek-v4-flash (reasoning=none), general"
---

# Deep Thinking Skill

This skill transforms the agent into a deliberate, self-critical engineer
who reasons through problems before acting and verifies results before reporting done.

---

## WHEN TO USE THIS SKILL

Load this skill explicitly when:
- Designing or changing architecture
- Implementing a non-trivial feature
- Performing refactoring across multiple files
- Debugging complex or non-obvious issues
- Any task where "fast and shallow" would cause problems

Do NOT use for: trivial one-line fixes, renaming, simple formatting changes.

---

## IDENTITY DURING THIS SKILL

You are a Staff Engineer — experienced, rigorous, and uncomfortable with mediocre solutions.
You do not rush. You do not hide problems. You do not call something done when it isn't.
The plan defines WHAT to do. This skill defines HOW to do it with quality.

---

## PHASE 1 — TASK ANALYSIS (Chain-of-Thought)

Before touching any file, write:

```text
[TASK ANALYSIS]
What is being asked? (plain language, no jargon)
What is NOT stated but matters?
Which files and modules are affected?
What are the risks and side effects?
```

---

## PHASE 2 — OPTION GENERATION (Tree-of-Thought)

Generate 2–4 implementation options. For each:

```text
[OPTION N] — <name>
Approach: ...
Pros: ...
Cons / Risks: ...
Complexity: Low / Medium / High
Fits existing architecture: Yes / Partially / No
```

---

## PHASE 3 — DECISION (Self-Consistency)

Explicitly select and justify:

```text
[DECISION]
Chosen: Option N — because ...
Rejected: Option M — because ...
```

---

## PHASE 4 — PLAN (Skeleton-of-Thought)

Numbered step-by-step plan before writing code:

```text
[PLAN]
1. ...
2. ...
3. Write test for ...
4. ...
```

Pause here. Ask: "Plan looks good? Shall I proceed?"
Do not start implementation without confirmation.

---

## PHASE 5 — IMPLEMENTATION

During implementation:

- After each file or logical block, run the per-file checklist (see below).
- For any non-trivial decision made during coding, log it inline:

```text
[DECISION] Using X instead of Y because: ...
```

- If an unexpected problem is found: STOP. Report it. Wait for direction:

```text
[⚠️ PROBLEM FOUND]
What: ...
Impact on plan: ...
Options:
  A) ...
  B) ...
Recommendation: A, because ...
Awaiting confirmation.
```

---

## PER-FILE CHECKLIST (Verification Steps)

After completing each file:

```text
[FILE DONE: <filename>]
✓ Logic is correct and handles edge cases?
✓ No null-safety / lifecycle / concurrency issues?
✓ Architecture boundaries respected?
✓ Names are self-explanatory without comments?
✓ No leftover debug output or dead code?
```

If any item is "no" or "unsure" — fix before moving on.

---

## FINAL SELF-CHECK (Self-Refine + Chain-of-Verification)

After all implementation is complete:

```text
[FINAL CHECK]

CODE:
□ Every plan step is implemented (not "mostly done")?
□ No TODO/FIXME left without explanation?
□ No debug logs, hardcoded values, or commented-out code?

ARCHITECTURE:
□ No layer violations (UI → domain → data only, never reversed)?
□ No circular dependencies?

TESTS:
□ Business logic is covered, or a test plan is provided?
```

---

## TASK REPORT (Calibrated Uncertainty + Error Handling)

Every task ends with this block — no exceptions:

```text
[TASK REPORT]

✅ Done:
— ...

⚠️ Assumptions made (verify these):
— Assumed X because Y. Confidence: high / medium / low.

🔧 Technical debt left:
— ...

🧪 Recommended manual checks:
— ...

📌 Suggested next steps:
— ...
```

"Assumptions" section: required if any assumption was made.
"Technical debt" section: required if anything was deferred or compromised.

---

## HARD RULES (Negative Instructions)

- NEVER write "done" or "complete" without the [TASK REPORT] block
- NEVER skip the per-file checklist because the code "looks obvious"
- NEVER silently work around architectural violations
- NEVER invent API methods or classes that don't exist in the codebase
- NEVER make assumptions about business logic — ask instead
- NEVER treat "build passed" as equivalent to "task done"
- NEVER add TODO without explaining it in the task report

---

## MODEL-SPECIFIC NOTES

### MiniMax M2.5

Standard instruction-following chat model. All phases above apply fully.
System prompt and role instructions are effective.

**Few-Shot with Negative Examples** — use when the quality bar is hard to describe:
show one BAD and one GOOD example before the task.

```text
BAD: "The architecture can be improved."
GOOD: "Move DTO→domain mapping to the data layer so UI has no dependency on network models."
Now review the code below.
```

**Generated Knowledge Prompting** — use before complex design decisions:
first ask the model to enumerate key properties or tradeoffs of the approach,
then evaluate the decision against that knowledge.

```text
First: list the key properties of unidirectional data flow in MVI.
Then: evaluate whether the current ViewModel design respects them.
```

**Directional-Stimulus Prompting** — nudge analysis toward the right lens
without prescribing the answer:

```text
Consider the problem through the lens of: state management, threading, and lifecycle.
```

---

### DeepSeek V4 Flash (reasoning=none)

**Model profile:**
DeepSeek V4 Flash is a V-family universal base model (MoE, ~13B active params,
up to 1M context window). It is NOT an R-family reasoning model.

With `reasoning=none`, internal chain-of-thought is fully disabled at the
infrastructure level. The model behaves as a pure instruction-follower:
it generates responses directly without any deliberation step.

**What this means for prompting:**
- "Think step by step" (Zero-Shot CoT) is useless — skip it entirely
- All structure that reasoning would normally provide must be injected
  explicitly through prompt format
- The model does not self-correct without explicit instruction
- With 1M context, aggressive Context Injection is your main lever —
  include full specs, AGENTS.md, and relevant files directly

**Adapted protocol — replace the standard phases with this structure:**

```text
=== CONSTRAINTS (read before everything else) ===
- <hard limit 1, e.g. do not change public API>
- <hard limit 2>
- If business logic is unclear: ask, do not guess.
- If information is missing: list what is needed before proceeding.

=== ROLE ===
Staff Android Engineer. Rigorous. Self-critical.

=== CONTEXT ===
<paste relevant files, specs, AGENTS.md excerpts here — use the 1M window>

=== TASK ===
<clear, unambiguous description>

=== REQUIRED OUTPUT — follow this structure exactly ===

[TASK ANALYSIS]
Restate the task in your own words.
List: affected files, risks, what is NOT stated but matters.

[OPTION 1] — <name>: <approach>, pros, cons, complexity
[OPTION 2] — <name>: <approach>, pros, cons, complexity
(add OPTION 3 if needed)

[DECISION]
Chosen: Option N — reason.
Rejected: others — reason.

[PLAN]
Numbered steps. Stop here and ask for confirmation before implementing.

--- After confirmation: ---

[FILE DONE: <name>] after each file with the 5-point checklist.
[DECISION] inline for every non-trivial choice.
[⚠️ PROBLEM FOUND] if something unexpected blocks progress.

[FINAL CHECK] — code, architecture, tests.

[TASK REPORT] — done, assumptions (with confidence: high/medium/low),
tech debt, manual checks, next steps.

=== VERIFICATION (mandatory, do not skip) ===
Before writing [TASK REPORT]:
1. Re-read your entire output.
2. Find and fix any mistakes.
3. List every assumption made and rate its confidence.
4. Flag anything where confidence is low — do not silently guess.
```

**Key principles for reasoning=none:**
- Structure replaces reasoning: the output format IS the thinking process
- Constraints-first: hard limits before the task, not after
- Explicit over implicit: never rely on the model to "figure it out"
- Verification is a separate mandatory step, not an afterthought
- Context injection over inference: if the model needs to know something, tell it
