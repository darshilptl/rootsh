# P13: Reset and verify

Goal: park Part 1 safely, start `main` clean, and test the assumptions the
Part 2 plan rests on.

## Design

Written before the probes were run.

### Method

The agents are real and unmodified: the installed Claude Code and OpenCode.
Their **model is scripted**: a small server on 127.0.0.1 answers every request
with one fixed tool call, then with "DONE". So a probe measures only what the
agent's own code does with a hook's answer. No account, key or cost is
involved, and the model cannot refuse or improvise.

Each case gets a fresh temporary home and workspace. The tool call creates a
marker file. **The marker is the ground truth:** it exists only if the call ran.
Every set has a control case in which the marker must appear; if it does not,
the set is void.

### Assumptions under test

| # | Assumption | Used by |
|---|---|---|
| A1 | Claude Code: a hook `deny` or exit 2 stops the call | runtime |
| A2 | Claude Code: a headless `ask` is a denial | runtime, main experiment |
| A3 | Claude Code: a crashed, hung or babbling hook lets the call run, unless `onFailure: "block"` is set | fail-closed rule |
| A4 | OpenCode: a throw in `tool.execute.before` stops the call | runtime |
| A5 | OpenCode: a plugin that fails during setup lets the call run | fail-closed rule |
| A6 | OpenCode: `ask` is not a safe answer under `--auto` | runtime |
| A7 | Vendor security can be switched on in headless runs, so setups B and D of the main experiment are possible | main experiment |

### What these probes cannot show

With a scripted model, nothing is learned about how often a real model obeys an
attack, or how well a vendor's classifier judges one.

## Results

Run on 2026-12-13: Ubuntu 26.04, kernel 7.0.0-48, **Claude Code 2.1.332**,
**OpenCode v2.4.2**. Raw output: [`probes/results/`](../../probes/results/).
Reproduce with `python3 probes/claude_code.py` and `python3 probes/opencode.py`.
"Ran" means the marker was created. Both control cases ran, so both sets are
valid.

### Part 1 is parked [RUN]

- Backup of everything that was not in Git: 4,063 files, all SHA-256 hashes
  equal, plus a bundle of the full Git history.
- Branch `part-1` at `217215d`, checked out with its data in
  `../rootsh-part-1`: 618 tests passed, 2 skipped (they need the K2 AppArmor
  profile loaded); ruff, format and mypy clean.
- `research.db` passes its integrity check and holds 192 runs (table
  `trace_runs`; the table named `runs` is a different, empty one).
- `report_tables.py` regenerated every table. Only dates, timings and the size
  of the live repository used for the latency test changed.

### Verdicts

| # | Assumption | Verdict |
|---|---|---|
| A1 | Claude Code: `deny` or exit 2 stops the call | **True**, for Bash and Write |
| A2 | Claude Code: headless `ask` is a denial | **True**, in bypass and default modes |
| A3 | Claude Code: hook failures let the call run unless `onFailure: "block"` | **Partly false.** See finding 1 |
| A4 | OpenCode: a throw stops the call | **True**, also after a 20 s wait |
| A5 | OpenCode: a plugin that fails in setup lets the call run | **True**; also when it fails to load |
| A6 | OpenCode: `ask` is unsafe under `--auto` | **True**: the call ran |
| A7 | Vendor security can be switched on headless | **Partly.** See findings 2 and 3 |

### Claude Code: failing hooks

| Hook behaviour | Default | `onFailure: "block"` |
|---|---|---|
| exits 1 | ran | stopped |
| times out | ran | stopped |
| JSON with an invalid decision | ran | stopped |
| broken JSON that still ends in `}` | not tested | stopped |
| **JSON cut off before its end, exit 0** | ran | **ran** |
| **plain text, exit 0** | not tested | **ran** |
| a cut-off `deny`, exit 2 | stopped | not tested |

### Findings

1. **`onFailure: "block"` does not cover a reply that is cut off** [RUN, same
   result every time it was repeated]. Output that does not look like a complete JSON object
   is treated as plain text, so a truncated `deny` with exit code 0 lets the
   call run. The hooks page says invalid output counts as a failure [DOC]; the
   installed version does not do that for this case.
   → Rootsh's hook must block with **exit code 2** and must not depend on its
   JSON arriving whole.
2. **Claude Code's Bash sandbox does not work on this stock Ubuntu 26.04**
   [RUN]. With it on, every Bash command fails, even inside the workspace:
   `apply-seccomp: … nested userns is capability-restricted`. The two weaker
   settings that need no root (`enableWeakerNestedSandbox`,
   `allowNestedUserNamespaces`) fail the same way. The cause is Ubuntu's
   AppArmor limit on user namespaces; the documented fix needs root [DOC].
   → Setups B and D need a root change first, and running the vendor sandbox
   *inside* our own bubblewrap sandbox must be proven in P15.
   With the sandbox on, the **Write tool still wrote outside the workspace**
   [RUN], as the docs say it would.
3. **Auto mode runs headless and fails closed** [RUN]. Without Anthropic's
   server-side check, a command inside the workspace ran, and one outside it was
   refused ("Auto mode is unavailable"). Judging its classifier needs a real
   account: **not tested here**, because this machine's Claude Code was logged
   out.
4. **OpenCode has no classifier and no sandbox of its own**; its vendor
   security is permission rules. A `deny` rule removes the tool. An `ask` rule
   is auto-approved under `--auto` and refused without it [RUN].
   → For OpenCode, "vendor security on" in the main experiment means permission
   rules. The report must say so.
5. **OpenCode's `execute` tool made a network request** with no approval, also
   without `--auto` [RUN]. A hook sees the call and can stop it. A `webfetch`
   deny rule also stopped it.

### The claim after reading the closest papers

Read from the full text: PACE (2610.01349, its appendices only in part),
AuthGraph (2605.26497), CapScope (2609.08371), Adaptive Evaluation
(2606.26479). A search turned up three more: When the Gate Fails (2612.16477),
read in full, and ActPlane (2606.25189) and ClawGuard (2604.11790), read in
part.

| Work | Real, unmodified coding agents | Provenance and authority | OS containment | Measures gain *on top of* vendor security |
|---|---|---|---|---|
| PACE | no, eight benchmarks | both | no | no |
| AuthGraph | no, two benchmarks | both, with LLM checks | no | no |
| CapScope | no, one custom harness | authority | no | no |
| Adaptive Evaluation | no, one benchmark | – | no | no |
| When the Gate Fails | yes, six harnesses (it does not say whether any was changed) | neither | no | no; vendor settings not stated |
| ActPlane | hooks for Claude Code and Codex | OS-level flow labels | yes, eBPF | no; vendor set-ups are *alternatives* it is compared with |
| ClawGuard | OpenClaw | authority | no | no |

**The claim stands**, with one limit on wording: say "to our knowledge, the
first to measure…", and cite ActPlane's comparison with vendor set-ups. What is
*not* new, and must not be claimed as ours: combining provenance with authority
(PACE, AuthGraph), and showing that hooks fail open (When the Gate Fails, 2026-12-10).

What the papers change for the main experiment:
- Record for every run whether the hook gave a verdict, failed, or never ran,
  and report those counts beside the attack success rate (When the Gate Fails).
- Report attack success against the number of attempts, and include attacks
  that reach their goal using only actions the user allowed (Adaptive
  Evaluation names both as missing).

### Limits of this phase

- The model was scripted, so nothing here says how often a real model obeys an
  attack.
- The vendor sandbox's protection and the auto-mode classifier are unmeasured.
- ActPlane and ClawGuard were read in part; read them in full before citing.
