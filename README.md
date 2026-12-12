# raten-enggchallenge

An agentic delivery framework. Four agents take a GitHub issue to a merged pull request, and the CI pipeline decides whether the change merges.

## Pipeline

```
issue -> engineering-manager (intake, requirements.md)
      -> release-engineer (feature branch)
      -> qa (independent tests from requirements)
      -> engineer (plan, implement, unit tests, push)
      -> release-engineer (PR, auto-merge)
      -> CI: gitleaks + verify
           red   -> merge blocked -> failure excerpt to engineer -> fix -> retry (max 3)
           green -> auto-merge to main
```

## Agents

| Agent | Brief name | Model | Role |
|---|---|---|---|
| engineering-manager | orchestrator | sonnet | Runs the delivery as the main session, dispatches the others, enforces the gate |
| engineer | developer | opus | Plans, implements, unit-tests, fixes |
| qa | QA | opus | Independent tests from requirements, failure hunting |
| release-engineer | devops | haiku | Branches, PRs, CI, protection, auto-merge |

## How to run

1. Open an issue with the ticket form. Write it yourself, and only run the workflow on issues you wrote.
2. From this repo, start the manager: `claude --agent engineering-manager`, then `/deliver <issue#>`.
3. Watch the issue comments and the PR checks.

## Number guessing game

A command-line game (Python 3.9 or later, standard library only). From the repo root:

```
python -m guessing_game
```

Rules:
- The game picks a secret whole number from 1 to 100.
- You have 7 guesses. After each guess the game tells you to go higher or lower.
- Invalid input (empty, not a whole number, or outside 1 to 100) shows a message and does not use a guess.
- Quit at any time with Ctrl-D (Linux, macOS) or Ctrl-Z then Enter (Windows).

Run the tests:

```
powershell -File scripts/verify.ps1 -Suite unit
powershell -File scripts/verify.ps1 -Suite qa
```

Or directly with `python -m unittest discover -s tests/unit -v` (or `tests/qa`).

## Approval policy

The pipeline is the only approver. A PR merges when its required checks pass. No agent merges, and the QA report is advisory. Changes to `.github/`, `.claude/`, `scripts/` and `CLAUDE.md` need approval from the code owner.

## Known limits

- **QA isolation is soft.** QA is instructed not to read the engineer's plan, but this is a prompt rule. The plan is kept under `work/`, which is git-ignored.
- **Deny rules are global.** Claude Code permissions apply to the whole session, not per agent. CI, CODEOWNERS and branch protection are the hard controls.
- **Agents push as the repo owner.** Until agents use a non-admin token, they could in principle change protection settings. The deny list blocks this, but it is not a hard control.
- **Tests can be deleted.** No check stops an agent removing a test. A test-count check is planned.

## Repository layout

```
.claude/        agents, slash command, permissions
.github/        CI workflow, PR template, issue form, CODEOWNERS
scripts/        verify.ps1, the test-harness entry point
tests/unit/     engineer's tests (created with the first application ticket)
tests/qa/       QA's tests (created with the first application ticket)
work/           per-run artifacts, git-ignored
CLAUDE.md       rules every agent follows
```
