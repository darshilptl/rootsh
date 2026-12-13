# Rootsh

Rootsh is a defense layer for coding agents. Before an agent acts, Rootsh
decides whether the user authorized that action, and stops it when they did
not.

**Status:** Part 2 has just started, and nothing here is installable yet.

- **Part 2 (this branch)** asks one question: does Rootsh add measurable
  protection on top of the agents' own security, without modifying the
  agents?
- **Part 1** is finished: a working Python prototype for Claude Code and
  OpenCode on Ubuntu, with every reported number. It is at tag
  [`v0.12.0`](https://github.com/darshilptl/rootsh/tree/v0.12.0).

| Read | For |
|---|---|
| [docs/threat-model.md](docs/threat-model.md) | what Rootsh defends against, and what it does not |
| [docs/phases/](docs/phases/) | the design and results of each phase |
| [AGENTS.md](AGENTS.md) | the working rules |

## Licence

Code is under [Apache-2.0](LICENSE). Datasets published by this project are
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This covers
Part 2; Part 1 (`v0.12.0`) was published without a licence.
