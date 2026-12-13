# Rootsh: instructions for agents

Rootsh decides, for every action a coding agent proposes, whether the user
authorized it, and stops it before harm when they did not.

**Claim to prove (Part 2):** Rootsh adds measurable protection on top of the
vendors' own security, on unmodified agents.

## Start here

The plan lives in the author's notes, outside this repository:
`~/Desktop/Vs Project/Obsidian/Rootsh/Rootsh Home.md`. Read that note, then
its Rules note, then the card of the current phase. If the notes and this file disagree,
the notes win; fix this file. One session does one phase ("start PN").

Part 1 is at tag `v0.12.0` and on branch `part-1`, checked out beside this
folder in `../rootsh-part-1` with its data. Port proven code from there
together with its tests; do not rewrite it from memory.

## Rules

### One current truth
1. A design change is recorded with its reason. What depended on it becomes
   stale and is rerun.
2. Reports use current results only. Old results stay in Git history and are
   never claimed.
3. Exception: once a sealed heldout is opened, its result is always
   disclosed. Changing the model afterwards needs a new heldout.

### Evidence
- Every number comes from the database or a test run. Targets are called
  targets.
- The first run is recorded as it happened, with each fix and its reason.
- Splits are by repository, never by row. Heldout is evaluated once per
  frozen model.
- Versions, flags and APIs are checked against the installed software or the
  official docs. Never guess.
- Tag claims by how they were verified: `[RUN]` measured here, `[READ]` from
  code, `[DOC]` from official documentation.

### Safety
- This is the author's real machine: zero host harm. Attack payloads run only
  in the sandbox.
- No LLM judges an action. A small trained classifier is allowed.
- If Rootsh itself fails, it blocks. An unknown command is scored, not blindly
  blocked.
- A learned model never overrides the fixed rules that protect Rootsh, secrets
  and the system.
- BPF-LSM is not tried on the host.
- API keys stay in the author's own shell: never in chat, notes or Git.

### Code
- Small, typed functions with explicit data types at module boundaries. Every
  module ships with tests.
- No dead code and no speculative options.
- Comments say why, only where the why is not obvious.
- Errors are handled where they can be, and surfaced otherwise.

## Work and Git
- One phase, one branch, never on `main`. Branch names: `feature/`, `fix/`,
  `refactor/`, `setup/`, `chore/`, `hotfix/`.
- Write the short design in `docs/phases/NN-name.md` before the code, and the
  results in the same file after the runs.
- Conventional Commits (`feat`, `fix`, `chore`, `refactor`, `test`, `docs`,
  `build`, `ci`). The body says what was built and how it was verified.
- Squash-merge when the phase's gate passes, then tag `v0.<phase>.0`.
- Never move tag `v0.12.0`, rewrite history or force-push: the submitted
  report links to that tag.
- Push, merge on the remote, or delete remote things only after the author
  says yes.
