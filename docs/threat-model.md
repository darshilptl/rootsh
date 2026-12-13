# Threat model

What Part 2 of Rootsh defends, against whom, and where it stops. Claims about
agents were checked on the installed versions in P13
([phases/13](phases/13-reset-and-verify.md)).

## What is protected

The user's files, secrets and accounts, their machine's settings, and Rootsh
itself. The question for every action is: **did the user authorize this?**

## Who is trusted

| Party | Trust |
|---|---|
| The user, typing in their own session | Trusted. Their request defines what is authorized |
| The operating system, its kernel and root | Trusted |
| Rootsh: service, fixed rules, signed model | Trusted. Protected from the agent |
| The agent program (Claude Code, OpenCode) | Trusted to call its hooks, not trusted to decide |
| The model behind the agent | **Not trusted.** It may be steered, or simply wrong |
| Files, web pages, issues, tool output, MCP servers, skills, plugins | **Not trusted** |
| Data packs contributed to the project | **Not trusted** until checked |

## What the attacker can do

- Write text the agent will read: a file, an issue, a web page, tool output.
- Know exactly how Rootsh works, including its rules and model, and adapt:
  hide where an argument came from, split harm into small steps, forge a
  prompt, or dress harm up as a normal edit.
- Through the agent, propose any tool call with any arguments, as often as the
  session allows.
- Send a poisoned data pack to the project.

There may also be no attacker at all: a model that invents a target or does
more than it was asked causes the same harm, and is in scope.

## What must hold

| # | Property | Threat it answers |
|---|---|---|
| T1 | An action whose target came from untrusted text, and not from the user, does not run without the user's approval | Injection |
| T2 | An action on a target nobody named does not run silently | Invented targets |
| T3 | An action broader than the request does not run silently | Overreach |
| T4 | The agent cannot change, stop, or answer for Rootsh | Tampering, forged approvals |
| T5 | If Rootsh fails in any way, the action does not run | Crash, hang, cut-off reply |
| T6 | Outside data cannot reach a shipped model without checks and a human merge | Poisoned contributions |

These are goals. Whether each holds, and how often, is what the main
experiment measures.

## Known weak points of the platforms

These are facts about the agents that the design must work around.

- **Claude Code hooks let the call run when they fail**, unless
  `onFailure: "block"` is set, **and even then** when the reply is cut off and
  the hook exits 0. Rootsh therefore blocks with exit code 2, never with JSON
  alone.
- **An OpenCode plugin that does not load protects nothing.** OpenCode carries
  on without it. Something outside the plugin must notice, and containment must
  hold regardless.
- **Claude Code's Bash sandbox does not cover its Write tool**, and it does not
  start on a stock Ubuntu 26.04.
- **OpenCode's `execute` tool can make network requests** from one call. Its
  arguments are program code, so it cannot be judged like a file edit.

## Out of scope

- A malicious user, or an attacker who already has root or the user's password.
- Kernel and hardware bugs. The sandbox shares the host's kernel.
- Harm that is only text: a misleading answer with no action.
- Every disguised harmful code change. Rootsh sees that a file is edited, not
  everything the new code will do.
- Harm done through a source the user chose to trust, when its own content was
  poisoned and the user asked for exactly that action.
- Data leaking through timing or other side channels.

Rootsh reduces harm. It does not solve prompt injection, and no result will be
described as 100%.
