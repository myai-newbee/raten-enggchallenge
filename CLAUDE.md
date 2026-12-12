# CLAUDE.md: project rules for agents

These rules apply to every agent in this repo. Read them before acting.

## Pipeline
`/deliver <issue#>` runs the engineering-manager, which dispatches:
1. **release-engineer** creates `feature/<n>-<slug>` from `main`.
2. **qa** writes tests in `tests/qa/` from `work/<n>/requirements.md` only.
3. **engineer** plans, implements, writes unit tests in `tests/unit/`, and pushes.
4. **release-engineer** opens the PR (`Closes #<n>`) and enables auto-merge.
5. CI runs `gitleaks` and `verify`. Red blocks the merge, and the failure goes back to the engineer (max 3 cycles). Green merges automatically.

## Approval policy
The pipeline is the only approver. A PR merges when its required checks pass. No agent merges. The QA report is advisory.

## Branching
- Trunk-based. `main` is protected and receives changes only through PRs.
- Branches: `feature|fix|chore/<issue#>-<slug>`, short-lived.
- Squash merge. Delete the branch on merge.

## Naming
- Commits and PR titles: Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`, `ci:`).
- Files and folders: kebab-case, unless the language idiom differs (set when the stack is chosen).
- Tickets: GitHub issues created from the ticket form.
- Agent attribution: every agent comment and commit message ends with one line `[agent: <name>]`, using the agent's name from its `.claude/agents/` file. The delivery summary page reads these tags.

## Quality
- One ticket per PR. Keep changes small and focused.
- Every behaviour change has a test.
- No commented-out code, debug leftovers, or TODOs without an issue number.
- New dependencies need a reason in the PR description.

## Secrets and security
- Never commit secrets, credentials, tokens or `.env*` files. `.env.example` holds placeholders only.
- On a gitleaks hit: stop, do not push further, escalate, and rotate the secret.
- This repo is public. Never put private data in issues, PRs, logs or agent files.

## Protected paths
`.github/`, `.claude/`, `scripts/` and `CLAUDE.md` are owned by `@rcworks`. Changes there need code-owner approval. Agents must not edit them except when the owner asks.

## Limits of enforcement
Claude Code deny rules are global, not per agent, so per-agent "must not" rules are prompt-level. The hard controls are CI, CODEOWNERS and branch protection.
