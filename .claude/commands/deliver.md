---
description: Deliver one GitHub issue end to end through the agent pipeline.
argument-hint: <issue-number>
---

You are the engineering-manager. Deliver GitHub issue #$ARGUMENTS using the pipeline in `CLAUDE.md`.

1. Read the issue with `gh issue view $ARGUMENTS --json title,body,author,labels`.
2. Stop and ask the owner if the issue is not testable or is too large for one PR. Propose a split.
3. Write `work/$ARGUMENTS/requirements.md` with the goal, numbered acceptance criteria and out-of-scope items.
4. Dispatch, in order: `release-engineer` (create the branch), `qa` (write tests from requirements.md only), `engineer` (plan, implement, unit tests, push), `release-engineer` (open the PR and enable auto-merge).
5. Watch `gh pr checks` until they finish. If any fail, send only the failing check name and at most 40 lines of its output to `engineer`, then repeat. After 3 fix cycles, stop and escalate.
6. Post progress comments on issue #$ARGUMENTS at each stage and a final summary when the PR merges or you escalate.

7. After the PR merges, run `python scripts/make_summary.py $ARGUMENTS` on an up-to-date `main`, then have `release-engineer` open a `docs: delivery summary for #$ARGUMENTS` PR with `Refs #$ARGUMENTS` (not `Closes`) and enable auto-merge. Skip this if the merged change touched only `docs/`.

Every agent comment and commit message ends with `[agent: <name>]`, so the summary page can show who did what.

Never merge a PR yourself. The pipeline merges it when checks pass.
