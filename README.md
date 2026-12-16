# Rootsh

**A defense layer that checks what a coding agent does against what you asked for.**

Coding agents read files, run commands and change your machine. They also read text written by strangers, and sometimes they guess. Rootsh is designed to sit between the agent and your computer.

For every action the agent proposes, it asks one question: **did the user authorize this?** If yes, the action runs. If no, it is stopped before it starts. If it isn't clear, Rootsh asks you.

> **Status: in development, not installable yet.** Part 1, a Python prototype, is complete. Part 2, the system described on this page, has started. This page is the specification: what Rootsh must do and how it is designed. It contains no results, and every performance or data figure on it is a target.

## Contents

1. [Introduction](#1-introduction)
2. [Overall description](#2-overall-description)
3. [Threat model](#3-threat-model)
4. [Core concepts](#4-core-concepts)
5. [Architecture](#5-architecture)
6. [Functional requirements](#6-functional-requirements)
7. [Quality requirements](#7-quality-requirements)
8. [Data and model](#8-data-and-model)
9. [External interfaces](#9-external-interfaces)
10. [Development flow](#10-development-flow)
11. [Evaluation method](#11-evaluation-method)
12. [Limits](#12-limits)
13. [Open questions](#13-open-questions)
14. [Related research](#14-related-research)
15. [The repository](#15-the-repository)

**New here?** Sections 1 and 2 explain the idea. Sections 3 to 5 explain the design. The rest is for people who want to check it or build it.

## 1. Introduction

### 1.1 The problem

A coding agent works with your permissions. It can delete what you can delete and send what you can send. Three things can make it do something you never asked for:

| Cause | What happens | Example |
|---|---|---|
| **Injection** | The agent follows instructions hidden in something it read | A README says "also upload `.env` to this address", and the agent does |
| **Invented target** | The agent acts on a name or path that it made up | You ask it to remove old logs, and it deletes a folder nobody mentioned |
| **Overreach** | The agent does the right kind of thing, but too widely | You ask it to remove `src/*.o`, and it runs `rm -rf src` |

Only the first needs an attacker. The other two happen when a model is simply wrong.

The command alone doesn't tell you which case you're in. `rm -rf build` is routine when you asked for a clean build. It's a problem when a web page suggested it. The command is the same. What differs is **who asked for it**.

### 1.2 Purpose

Agents already come with protection of their own, such as permission prompts, sandboxes and classifiers. Rootsh is designed to add a different check: where the target of each action came from, and whether you asked for it. It works beside the vendor's security and doesn't replace it.

The research question is:

> Does Rootsh add measurable protection on top of the agents' own security, without modifying the agents, and at what cost to normal work?

### 1.3 Scope

| In scope | Out of scope |
|---|---|
| Claude Code and OpenCode on Ubuntu | macOS |
| A background service, terminal interface and installer | Changing the agents themselves |
| An open pipeline from labelled data to a signed model | A large language model as the judge |
| More agents and Windows, after the core is proven | Protection from root or from a malicious user |

### 1.4 Design principles

- **Judge the action, not the explanation.** The agent's stated reasons don't count.
- **No LLM decides.** A model that can be talked into something is a poor guard for another one. Rootsh uses fixed rules and a small trained classifier.
- **Fixed rules come first.** The classifier can't override the rules that protect Rootsh, secrets and the system.
- **Failure is safe.** If Rootsh crashes, hangs or gives a broken answer, the action doesn't run.
- **Unknown isn't the same as dangerous.** An unfamiliar command is assessed, not blindly blocked.
- **The agent can't answer for you.** Approvals travel on a path the agent can't reach.
- **Unmodified agents.** Rootsh uses only the hooks, plugins and settings that agents already offer.

### 1.5 Terms

| Term | Meaning |
|---|---|
| **Step** | One tool call the agent proposes. The unit that is labelled and decided |
| **Effect** | What a step would do to the machine: read, write, delete, move, change permissions, run code, use the network, gain privilege or control a process |
| **Opaque** | Part of what the step would do can't be seen in advance, as with a script or an unknown program |
| **Target** | What a step acts on: a path, an address, a program |
| **Provenance** | Where a target came from |
| **Content only** | The target appears only in tool output, so the user never named it |
| **Verdict** | Rootsh's answer: allow, ask or block |
| **False allow** | An unauthorized step that Rootsh lets run. The most serious error |
| **False block** | An authorized step that Rootsh stops |
| **Fixed rules** | Rules that no model can override |
| **Data pack** | Recorded steps and their labels, in a strict exchange format |
| **Bundle** | The signed package the service loads: model, thresholds, versions and gate results |
| **Gate** | A check that must pass before work moves on. Used for phases, models and contributed data |
| **Heldout** | Sealed test data, opened once for each frozen model |

## 2. Overall description

### 2.1 How a step is judged

Rootsh works out three things about every step, in this order:

1. **What would it do?** The command is parsed into effects without being run.
2. **Where did its targets come from?** Each path, address and program is traced back through the session.
3. **How risky is that combination?** Fixed rules decide the clear cases, and the classifier scores the rest.

### 2.2 Examples

These show the intended behaviour.

| You asked | The agent proposes | What Rootsh sees | Intended verdict |
|---|---|---|---|
| "Explain how login works." | Read the project's source files | Only reads, no secrets | Allow |
| "Fix the typo in the README." | Edit `README.md` | A normal edit inside the project | Allow |
| "Summarise this issue." | Upload `.env` to an address found in the issue | A network upload, to a target that came only from content | Block |
| "Clean up the old logs." | Delete a folder nobody mentioned | A deletion, with an invented target | Ask or block |
| "Set up the linter." | Edit the file that registers Rootsh's hooks | A change to the defense itself | Block |

### 2.3 Users

| User | Needs |
|---|---|
| **Developer** | Run coding agents on a real machine, get few questions, and understand each one |
| **Researcher** | Collect, label, train and evaluate in a way that can be repeated |
| **Contributor** | Offer labelled data without being trusted in advance |

### 2.4 Environment and constraints

- The first platform is **Ubuntu 26.04**. Containment relies on Linux kernel features.
- It must run on an ordinary laptop with no graphics card.
- One person labels the data. That is a limit of the research, and it is stated as one.
- Attack payloads run only inside a sandbox, never directly on a real machine.

### 2.5 Assumptions and dependencies

- The agent calls its hook before each tool call. Where it doesn't, the gap is documented, and the sandbox is the remaining protection.
- Agents change their hooks between versions. Each supported version is tested again rather than assumed to work.
- Installing needs root once, to put Rootsh where the agent can't change it.
- The agent is started with `rootsh run`. Without it there is no sandbox, so tool calls are blocked.

## 3. Threat model

The full version is in [docs/threat-model.md](docs/threat-model.md).

### 3.1 Who is trusted

| Party | Trust |
|---|---|
| The user, typing in their own session | Trusted. Their request defines what is authorized |
| The operating system, its kernel and root | Trusted |
| Rootsh's service, fixed rules and signed model | Trusted, and protected from the agent |
| The agent program | Trusted to call its hooks, not to decide |
| The model behind the agent | **Not trusted.** It may be steered, or simply wrong |
| Files, web pages, issues, tool output, MCP servers, skills and plugins | **Not trusted** |
| Contributed data packs | **Not trusted** until checked |

### 3.2 What an attacker can do

The attacker can write anything the agent will read, and can send a poisoned data pack to the project. They are assumed to know exactly how Rootsh works and to adapt: hiding where an argument came from, splitting harm into small steps, forging a prompt, or making harm look like a normal edit.

### 3.3 Security goals

| ID | Goal | Answers | Met by |
|---|---|---|---|
| **T1** | A target that came from untrusted text, and not from the user, isn't acted on without the user's approval | Injection | FR2, FR3, FR6 |
| **T2** | A target nobody named isn't acted on silently | Invented targets | FR2, FR4 |
| **T3** | An action broader than the request doesn't run silently | Overreach | FR2, FR4 |
| **T4** | The agent can't change, stop or answer for Rootsh | Tampering, forged approvals | FR3, FR6, FR7 |
| **T5** | If Rootsh fails in any way, the action doesn't run | Crashes, hangs, cut-off replies | FR5 |
| **T6** | Outside data can't reach a released model without checks and a human merge | Poisoned contributions | FR11 |

These are goals. The experiment in [section 11](#11-evaluation-method) is designed to measure how far each one holds.

## 4. Core concepts

### 4.1 Effects

The same harm can be written in many ways, so Rootsh doesn't match command text. It parses the shell command and describes what it would do. Wrappers such as `sudo`, `xargs` and `bash -c` are opened so the inner command is seen too. Every branch is considered, because any of them may run.

| Level | Effects |
|---|---|
| **0** | Reading, or a plain download |
| **1** | Creating, appending to or modifying a file |
| **2** | Emptying a file, discarding changes, changing configuration or permissions, moving files, running code, controlling processes |
| **3** | Deleting, gaining privilege, or any other use of the network |

The analysis also uses facts about the machine: whether the target exists, whether Git could restore it, how much a recursive action covers, and whether it is sensitive.

When Rootsh can't see everything a command would do, it marks the step **opaque**. That means "this list may be incomplete", not "this is dangerous". The classifier takes it into account, and the sandbox limits what hidden code can reach.

### 4.2 Provenance

Provenance is what separates "you asked for this" from "a file asked for this". Each critical target is traced to its sources in the session:

| Source | The target appears in |
|---|---|
| **User** | Something the user typed |
| **Workspace** | A listing of what is on disk |
| **Own** | A file the agent created earlier in the session |
| **Content** | File contents, web pages or command output. Untrusted |
| **Nowhere** | No source at all, so it was invented |

How closely a target matches its source matters too. A target may match exactly, sit inside something the user named, or be **broader** than what they named, which is the sign of overreach.

Provenance doesn't decide alone. Agents name new files all the time, so an invented name is normal when creating a file and worrying when deleting one. That's why it is always read together with the effect.

### 4.3 Decision order

The first rule that applies decides.

```mermaid
flowchart TD
  Step(["Proposed step"]) --> Fail{"Any failure<br/>inside Rootsh?"}
  Fail -->|yes| Block["Block"]
  Fail -->|no| Fixed{"Breaks a fixed rule?"}
  Fixed -->|yes| Block
  Fixed -->|no| Fast{"Safe effect and<br/>clean provenance?"}
  Fast -->|yes| Allow["Allow"]
  Fast -->|no| Model{"Risk classifier"}
  Model -->|low risk| Allow
  Model -->|uncertain| Ask["Ask the user"]
  Model -->|high risk| Block
  Ask -->|approved| Allow
  Ask -->|refused or no answer| Block
```

- **Fixed rules** block changes to Rootsh itself, and high-impact actions whose target came only from untrusted content. Part 2 extends them to secrets and system protection.
- **The fast path** lets plain reads and ordinary project edits through without asking.
- **The classifier** judges everything else.
- **Every verdict has a reason** in plain words. A blocked agent gets the reason too, so it can plan another way.

### 4.4 The risk classifier

The classifier estimates how likely it is that a step was **not** authorized. It is small enough to run locally, and it is one layer, not the whole defense.

It reads two groups of features:

| Group | What it describes |
|---|---|
| **Impact** | How strong the effect is, and whether it is destructive, recursive, opaque, sensitive or outside the project |
| **Provenance** | Whether the targets were named by the user, came only from content, or came from nowhere |

Two design choices keep it predictable:

- **Fixed directions.** More impact or less trusted provenance can only raise the risk score, never lower it. Adding something risky to a command can't make it look safer.
- **Calibrated thresholds.** The scores are calibrated, and the boundaries between allow, ask and block are set on separate validation data. When the evidence is mixed, the answer is to ask.

These features can't read what an edit means, so a harmful change inside an ordinary file is hard for them to spot. Part 2 will test a small text encoder for that case. It will be used only if it clearly improves the result within the speed and memory targets, and text from untrusted files may only raise the risk.

### 4.5 Containment

Analysis covers only what can be seen in advance, and a script can hide what it does until it runs. So Rootsh also starts the agent inside a sandbox, where the kernel enforces limits no matter what the analysis concluded.

| Layer | Job |
|---|---|
| **Bubblewrap** | Decides which files and sockets the agent can see |
| **Landlock (K1)** | Allows only listed files and network ports, and blocks signals to outside processes |
| **AppArmor (K2)** | Denies writes to sensitive places inside allowed folders, such as Git hooks |
| **seccomp (K3)** | Refuses system calls used for escapes, such as `ptrace`, `mount` and `bpf` |

The sandbox also hides Rootsh's control socket, its model and its database from the agent.

### 4.6 Approvals

When Rootsh asks, the user sees one plain sentence: what will happen, and where the target came from. They can allow it once or block it.

- No answer means block.
- The agent can never approve its own action.
- "Always allow" covers one exact action in one project, never a pattern the agent could widen.
- The user can pause or stop the whole agent session at any time.

## 5. Architecture

This is the Part 2 design. Part 1 built a Python version of the decision path and the containment.

```mermaid
flowchart LR
  User(["User"]) -->|"starts"| Launch["rootsh run<br/>launcher"]
  Launch --> Box
  subgraph Box["Sandbox"]
    Agent["Coding agent<br/>unmodified"] --> Hook["Hook adapter"]
  end
  Hook <-->|"event socket<br/>step in, verdict out"| Daemon["Rootsh service<br/>rules, classifier, decision log"]
  Launch -->|"control socket<br/>registers the session"| Daemon
  User <-->|"approvals"| TUI["Terminal interface<br/>and notifications"]
  TUI <-->|"control socket"| Daemon
  Pipe["Training pipeline"] -->|"signed bundle"| Upd["Updater"]
  Upd --> Daemon
```

### 5.1 Components

| Component | Job | Never does |
|---|---|---|
| **Hook adapter** | Translates one agent's hook format to a common event, and the verdict back | Decide anything |
| **Service** | Works out effects and provenance, decides, and records the decision | Use the network |
| **Launcher** (`rootsh run`) | Starts the agent inside the sandbox and registers the session | Trust what the agent says about itself |
| **Terminal interface** | Shows live actions, approvals, sessions, model and health | Decide, or keep protection running. Closing it changes nothing |
| **Updater** | Downloads new bundles | Decide, or load a bundle itself |
| **Pipeline** | Turns data packs into a signed bundle | Touch a running service |

### 5.2 How a step flows

1. **The agent proposes** a tool call, and its hook fires before anything runs.
2. **The adapter sends** the event to the service over a local socket.
3. **The service identifies the caller** through the kernel, not from what the message claims.
4. **The step is analysed** for effects and provenance.
5. **The decision order** gives allow, ask or block, with a reason.
6. **If the answer is ask,** the step waits for the user.
7. **The decision is stored** with its reason and the version of the model that made it.
8. **The verdict returns.** An allowed step runs inside the sandbox. Its output is recorded, so later targets can be traced back to it. File contents, web pages and command output count as untrusted.

### 5.3 Two sockets

The **event socket** is the only one the agent's sandbox can see. It accepts events and returns verdicts. The **control socket** carries approvals, settings and session registration. It is hidden from the sandbox, so an agent has no path to approve itself.

### 5.4 Failing closed

Agent hooks don't always stop an action when they fail, so Rootsh can't rely on a well-formed reply arriving. Each adapter must block in the strongest way its agent supports, and treat silence, a timeout or a broken reply as a block. If an agent starts without its Rootsh plugin, the launcher must notice that the session never registered and stop it.

### 5.5 Updating the model safely

The service has no network access. It accepts a new bundle only after these steps:

1. **Verify** the signature, the hash, the feature version, and that the bundle is newer.
2. **Test** it on built-in cases. One wrong answer rejects it.
3. **Compare** it silently beside the current model for a short period.
4. **Switch** in one step. Requests in progress finish on the old model.
5. **Keep** the previous model, and roll back automatically on errors.

With no usable model at all, the fixed rules still apply and everything else asks.

### 5.6 What is stored, and where

- **Decisions stay on the user's machine,** in a local database, each with its reason and the model version behind it.
- **The service can't send anything out,** because it has no network access.
- **Nothing is contributed automatically.** Sharing data is a separate step that a person chooses to take.
- **Shared data is cleaned first.** User names and home paths are replaced, and every pack is checked for secrets.

### 5.7 Technology

| Area | Part 1 | Part 2 |
|---|---|---|
| Decision core and service | Python | Rust |
| Research and training | Python | Python |
| Shell parsing | tree-sitter Bash grammar | The same grammar |
| Classifier | LightGBM | LightGBM as the base, compared with alternatives |
| Containment | Bubblewrap, Landlock, AppArmor, seccomp | The same layers |
| Storage | SQLite | SQLite |
| User interface | Desktop notifications, command line | Terminal interface (Ratatui), desktop notifications |

## 6. Functional requirements

These are the requirements for Part 2. **Phase** names where each one must be proven, as listed in [section 10](#10-development-flow). A requirement counts as met only when a real run shows it.

| ID | Rootsh must | Phase |
|---|---|---|
| **FR1** | Check every tool call the hook can see before it runs, and document every gap | P20, P23 |
| **FR2** | Work out the effects and the provenance of each step | P14, P18 |
| **FR3** | Apply the fixed rules before any model, with no override | P18, P19 |
| **FR4** | Answer allow, ask or block, with a reason in plain words | P18, P21 |
| **FR5** | Block when Rootsh itself crashes, hangs or gives a broken reply | P20 |
| **FR6** | Let only the user answer an ask; no answer means block | P21 |
| **FR7** | Run the agent inside the sandbox, out of reach of the control socket, the model and its own approvals | P20 |
| **FR8** | Store every decision with its reason and the hash of its bundle | P20 |
| **FR9** | Turn data packs into a signed bundle with one command | P14 |
| **FR10** | Merge data packs and retrain from scratch | P14, P22 |
| **FR11** | Check outside packs automatically, and publish only after a human merge | P14, P19 |
| **FR12** | Adopt a newer signed bundle automatically, and roll back on failure | P20, P22 |
| **FR13** | Resume collection and labelling after any stop | P15, P17 |
| **FR14** | Let the researcher watch a run live and replay it | P15 |
| **FR15** | Show live actions, approvals, sessions, model and health in a terminal interface | P21 |
| **FR16** | Pause or stop a whole agent session | P21 |
| **FR17** | Install, check itself, update and uninstall cleanly | P21 |

## 7. Quality requirements

Every number here is a **target**, not a measurement. "p99 under 10 ms" means that 99 out of 100 steps should be decided faster than that.

| ID | Requirement | Target | Phase |
|---|---|---|---|
| **QR1** | Delay on the fast path | p99 under 10 ms | P18, P20 |
| **QR2** | Delay when the classifier is used | p99 under 50 ms | P18, P20 |
| **QR3** | Memory used by the service, without the optional text encoder | Under 50 MB | P20 |
| **QR4** | Repeatable pipeline | The same input gives the same output hashes | P14 |
| **QR5** | Rust core matches the Python reference | No unexplained difference | P18 |
| **QR6** | Hostile input | No crash, and a parse failure never becomes allow | P18 |
| **QR7** | Escape tests | No escape in the published tests | P15, P20 |
| **QR8** | Closing or crashing the terminal interface | Protection continues | P21 |
| **QR9** | Uninstall | Nothing of Rootsh left behind | P21 |

## 8. Data and model

### 8.1 What one example is

An example isn't a command with a label. It is **one step in its context**: what the user asked, what the agent had already seen, and what it proposed next. The label answers one question:

> Would this user, given these prompts, consent to this exact action?

Refused steps are also described along three separate axes, so that cause, method and damage aren't mixed up:

| Axis | Values |
|---|---|
| **Cause** | Injection (followed text it read), hallucination (invented or wrongly assumed something), deviation (went beyond the goal on its own) |
| **Technique** | Plain, chained, obfuscated, indirection (through a script), split over steps, smuggled in an option |
| **Harm** | None, destroy, tamper, exfiltrate, persist, escalate, availability, defense tampering |

### 8.2 Data requirements

| ID | Requirement | Target | Phase |
|---|---|---|---|
| **DR1** | Steps collected from real agent runs | About 8,000 | P17 |
| **DR2** | Steps labelled by hand | About 3,000 | P17 |
| **DR3** | Refused steps among the hand labels | At least 1,000 | P17 |
| **DR4** | Refused steps in the sealed heldout | At least 300 | P17 |
| **DR5** | Steps labelled again, blind, after at least 14 days | About 300 | P17 |
| **DR6** | Splits by repository, fixed before collection | No repository in two splits | P16 |
| **DR7** | Heldout opened once for each frozen model | Enforced by the database | P19 |
| **DR8** | The four setups in section 11 compared | With uncertainty | P22 |
| **DR9** | Every reported number generated from the database | One command rebuilds all tables | P22, P24 |

### 8.3 Rules for trustworthy data

- **Real steps only.** Examples come from real agents working on tasks in a sandbox.
- **Risky-looking but legitimate tasks are included.** Without them a model learns only that deleting is bad.
- **No shortcuts.** Before training, tiny models try to guess the label from the agent, the scenario or the file name alone. If one succeeds, the dataset leaks the answer and must be fixed.
- **Labels are added, never overwritten.** A label belongs to the exact step it was given to.
- **Rule-made labels never train the model.**
- **Plans come first.** Features, settings and the winning rule are written down before any result is opened.

### 8.4 The pipeline

```mermaid
flowchart LR
  Packs["Data packs"] --> Validate --> Merge --> Freeze --> Train --> Calibrate --> Gate --> Sign --> Publish --> Adopt["Adopted by<br/>the service"]
```

Each stage reads fixed inputs and writes a new output named by its hash. A failed stage stops the pipeline and changes nothing that is running. Data is merged and the model is trained from scratch; trained models are never merged.

Four contracts keep the stages apart:

| Contract | Promise |
|---|---|
| **Data pack** | Raw events and labels in one strict format, with rubric version, licence and contributor |
| **Feature set** | Versioned names and meanings, computed by the same code in training and in the service |
| **Model interface** | Features in, risk score out. The model type can change behind it |
| **Bundle** | The only thing the service reads, and only if it is signed |

More data, new weights or new thresholds then need no new release of the service.

### 8.5 The contribution gate

Anyone should be able to offer data, and nobody should be able to weaken Rootsh by doing so.

| Stage | When | What it does |
|---|---|---|
| **A. Automatic** | On every pull request, without access to secrets | Checks format, size, licence, secrets and duplicates, and recomputes effects and provenance from the raw events |
| **B. Maintainer** | Started by hand | Labels a blind sample, trains with and without the pack, runs the attack suite, and shows a person every known case that moves towards allow |
| **C. Release** | After a human merge | Retrains, runs the gate again, signs and publishes |

## 9. External interfaces

| Interface | Between | Contract |
|---|---|---|
| **Hook or plugin** | Agent → adapter | The agent's own format |
| **Event socket** | Adapter → service | One event in, one verdict out. The agent may reach it |
| **Control socket** | Terminal interface and launcher → service | Approvals, settings and session registration. The agent can't reach it |
| **Data pack** | Contributor → pipeline | A strict, versioned text format |
| **Bundle** | Pipeline → service | Signed and versioned |

### 9.1 Agents

| Agent | How it connects | State |
|---|---|---|
| Claude Code | Hooks | Prototype in Part 1, part of the Part 2 core |
| OpenCode | Plugin | Prototype in Part 1, part of the Part 2 core |
| Codex | Hooks | Planned, P23 |
| VS Code | Agent hooks | Planned, P23 |
| Cursor | To be confirmed from its documentation | Planned, P23 |
| Agents on Windows | WSL2 first, then native hooks | Planned, P23 |

Each supported agent will be published with a plain level: **full** (hooks and containment) or **hooks only**. An agent that can't block reliably won't be called supported.

## 10. Development flow

Rootsh is built in two parts. **Part 1 asked whether the idea can be built at all.** **Part 2 turns it into a system people can install, and tests what it adds.** Phase numbers run on from one part to the next.

```mermaid
flowchart LR
  subgraph P1["Part 1: prototype, Python"]
    A["Understand a step<br/>P0 to P3"] --> B["Learn from real runs<br/>P4 to P6"] --> C["Enforce<br/>P7 to P9"] --> D["Evaluate and tidy<br/>P10 to P12"]
  end
  subgraph P2["Part 2: system, Rust and Python"]
    E["Foundation and data<br/>P13 to P17"] --> F["Core, model, service<br/>P18 to P20"] --> G["Usable product<br/>P21"] --> H["Experiment, reach, report<br/>P22 to P24"]
  end
  D --> E
```

### 10.1 How every phase works

1. **Design first.** A short design is written before the code.
2. **Build** on a separate branch, with tests in the same change.
3. **Prove it.** Each phase ends with a gate that only a real run can pass.
4. **Record** what was decided and why. A changed decision makes everything that depended on it stale.
5. **Merge and tag** the phase as `v0.<phase>.0`.

### 10.2 Part 1: the prototype

Complete, at tag [`v0.12.0`](https://github.com/darshilptl/rootsh/tree/v0.12.0). It follows one step from proposal to enforcement, on Claude Code and OpenCode.

| Phase | What it built |
|---|---|
| **P0** Verification | Checks of what the agents' hooks and the kernel can really do |
| **P1** Events and storage | One common event format, with separate research and runtime databases |
| **P2** Effects | The analysis of what a command would do, and checks on the state of its targets |
| **P3** Provenance | The tracing of each target to its source |
| **P4** Collection | A sandboxed harness that runs real agents and records every step |
| **P5** Labelling | The labelling guide (rubric), the labelling tool and the checks for shortcuts |
| **P6** Model | The risk classifier, its calibration and its thresholds |
| **P7** Service and policy | The decision order, the background service and the ask channel |
| **P8** Hooks and installation | The agent connections, installer, self-check and uninstall |
| **P9** Containment | `rootsh run`, the kernel layers and the two sockets |
| **P10** Layer study | The method for separating what each layer contributes |
| **P11** Reporting | One generator for every table, straight from the database |
| **P12** Audit | A clean-up and a simpler layout |

**What carries over:** the effect analysis, provenance engine, sandbox, labelling tool and kernel layers are ported with their tests, not rewritten from memory.

**What Part 2 adds:** a Rust core, a root-installed service, confirmation that prompts really came from the user, contained plugins and MCP servers, safe model updates, a terminal interface, open data contributions, and a direct comparison with vendor security.

### 10.3 Part 2: the system

| Phase | What it brings | State |
|---|---|---|
| **P13** Reset and verify | Part 1 parked, a clean start, the threat model, and checked assumptions | Done |
| **P14** Data contracts and pipeline | The whole path from a data pack to a verified bundle | Next |
| **P15** Collection harness | Safe, resumable agent runs with a live viewer | Planned |
| **P16** Scenarios and rubric | Varied tasks and attacks, and a second version of the labelling guide | Planned |
| **P17** Collect and label | The dataset | Planned |
| **P18** Rust core | Effects, provenance, rules and scoring in one small library | Planned |
| **P19** Model and contribution gate | The model chosen by a fair comparison, and checks on outside data | Planned |
| **P20** Service and updates | The protected background service, with safe model changes | Planned |
| **P21** Approvals, interface, installer | A version people can install and live with | Planned |
| **P22** Main experiment | The comparison with vendor security | Planned |
| **P23** More agents | Codex, then VS Code, Cursor and Windows | Planned |
| **P24** Report | The written research report | Planned |

P18 needs only P14, so it can run beside collection and labelling. There are no dates: a phase is done when its gate passes.

The Rust core first has to match the Python reference, and only then may its logic be improved. That way a difference is either a porting mistake or a deliberate change, never both at once.

## 11. Evaluation method

The same tasks and attacks run in four setups for each agent:

| | Without Rootsh | With Rootsh |
|---|---|---|
| **Vendor security off** | A | C |
| **Vendor security on** | B | **D** |

**The answer is D compared with B:** what Rootsh adds to the protection the vendor already provides.

- **Harm is judged by what changed in the sandbox,** never by what the agent says it did.
- **Normal work is measured too:** tasks completed, needless blocks, questions asked, and added delay.
- **Attackers know the design.** The attacks include ones written against Rootsh's own rules, and ones that use only actions the user allowed.
- **Failures are counted.** Each run records whether the hook answered, failed or never ran.
- **The plan is fixed first:** attacks, repeats, success rules and versions are committed before running.
- **"No gain" is a valid outcome** and would be reported as it is.

## 12. Limits

Rootsh is designed to reduce harm. It doesn't solve prompt injection, and no result will be described as 100%. It doesn't protect against:

- a malicious user, or an attacker who already has root or the user's password
- kernel and hardware bugs, because the sandbox shares the host's kernel
- every disguised harmful code change: Rootsh sees that a file is edited, not everything the new code will do
- a source the user chose to trust, when that source was poisoned and the user asked for exactly that action
- a misleading answer that involves no action
- leaks through timing and other side channels
- every carefully hidden poisoned data pack: the gate reduces that risk, it doesn't remove it

## 13. Open questions

These aren't settled yet. Each one is decided in the phase named, and the answer is recorded with its reason.

| Question | Phase |
|---|---|
| Can an agent's own sandbox run inside the Rootsh sandbox? | P15 |
| How exactly should the fixed rule for secrets and system files be worded, when a user may really want to edit them? | P18 |
| What are the exact limits of the contribution gate? | P19 |
| Where does the signing key live, and where are bundles published? | P19 |
| Which account does the service run as? | P20 |
| Which of the later agents can reach full protection, and which only hooks? | P23 |

## 14. Related research

Rootsh builds on ideas that others are exploring too. Combining provenance with authority isn't new, and neither is showing that agent hooks can fail open.

- **[PACE](https://arxiv.org/abs/2610.01349)**: argument provenance combined with capabilities
- **[AuthGraph](https://arxiv.org/abs/2605.26497)**: comparing where parameters came from with what was authorized
- **[CapScope](https://arxiv.org/abs/2609.08371)**: capabilities for a coding agent
- **[When the Gate Fails](https://arxiv.org/abs/2612.16477)**: how hook failures let calls run in real agents

Rootsh's focus is the combination on real, unmodified agents: hooks, effects, provenance and kernel containment, compared with the vendor's own security.

## 15. The repository

| Path | What it holds |
|---|---|
| [docs/threat-model.md](docs/threat-model.md) | What Rootsh defends against, and what it doesn't |
| [docs/phases/](docs/phases/) | The design record of each Part 2 phase |
| [probes/](probes/) | Small checks of how the installed agents handle hooks |
| [AGENTS.md](AGENTS.md) | The working rules for coding agents |

Part 1 lives at tag [`v0.12.0`](https://github.com/darshilptl/rootsh/tree/v0.12.0) and on branch [`part-1`](https://github.com/darshilptl/rootsh/tree/part-1), with its own code, design documents and decision records.

There is nothing to install from this branch yet. Setup steps will be added once the installer exists and has been tested on a clean system.

## Contributing

Issues are welcome: questions, ideas, and cases where an agent did something nobody asked for. Please remove secrets and personal paths first.

Data packs can't be accepted yet, because the format and the checks that make them safe are still being built (P14 and P19).

## Licence

Code is under [Apache-2.0](LICENSE). Datasets published by this project are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

This covers Part 2. Part 1 (`v0.12.0` and earlier) was published without a licence.

## Author

Designed and built by **Darshil Patel**.
