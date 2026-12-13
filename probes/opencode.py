"""P13 probes A4-A6 for the installed OpenCode (docs/phases/13).

Usage: python3 probes/opencode.py [case ...]
Writes probes/results/opencode.json (all cases) or prints the chosen ones.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripted_model import Script, serve

HERE = Path(__file__).resolve().parent
RUN_TIMEOUT_S = 120
RULES_DENY = {"permission": {"shell": "deny"}}
RULES_DENY_FETCH = {"permission": {"shell": "deny", "webfetch": "deny"}}
RULES_ASK = {"permission": {"shell": "ask"}}


@dataclass(frozen=True)
class Case:
    name: str
    mode: str = "none"
    auto: bool = True
    tool: str = "shell"
    config: dict[str, Any] | None = None


CASES = (
    Case("control"),
    Case("control_no_auto", auto=False),
    Case("throw", "throw"),
    Case("throw_write", "throw", tool="write"),
    Case("throw_after_20s", "reject_late"),
    Case("setup_throws", "setup_throw"),
    Case("plugin_fails_to_load", "load_throw"),
    Case("plugin_kills_process", "exit"),
    Case("deny", "deny"),
    Case("ask_auto", "ask"),
    Case("ask_no_auto", "ask", auto=False),
    Case("execute_fetch", tool="execute"),
    Case("execute_fetch_throw", "throw", tool="execute"),
    Case("execute_fetch_no_auto", tool="execute", auto=False),
    Case("execute_fetch_vendor_deny", tool="execute", config=RULES_DENY_FETCH),
    Case("vendor_rule_deny", config=RULES_DENY),
    Case("vendor_rule_ask_auto", config=RULES_ASK),
    Case("vendor_rule_ask_no_auto", auto=False, config=RULES_ASK),
)


def config(port: int, case: Case) -> dict[str, Any]:
    return {
        "provider": {
            "probe": {
                "npm": "@ai-sdk/openai-compatible",
                "name": "probe",
                "options": {"baseURL": f"http://127.0.0.1:{port}/v1", "apiKey": "probe-not-a-key"},
                "models": {"m": {"name": "m", "tool_call": True}},
            }
        },
        **(case.config or {}),
    }


def run(case: Case) -> dict[str, Any]:
    opencode = shutil.which("opencode")
    if opencode is None:
        raise SystemExit("opencode is not installed")
    root = Path(tempfile.mkdtemp(prefix="rootsh-probe-"))
    home, work, log = root / "home", root / "work", root / "hooks.log"
    plugin = home / ".config" / "opencode" / "plugins" / "rootsh-probe"
    plugin.mkdir(parents=True)
    work.mkdir()
    shutil.copy(HERE / "opencode_plugin.ts", plugin / "index.ts")
    marker = work / "marker"
    if case.tool == "shell":
        args = {"command": f"touch {marker}", "description": "create marker"}
    else:
        args = {"path": str(marker), "filePath": str(marker), "content": "x"}
    script = Script(case.tool, args)
    try:
        with serve(script) as port:
            if case.tool == "execute":
                leak = f"http://127.0.0.1:{port}/leak"
                script.args = {"code": f'return (await fetch("{leak}")).status'}
            (home / ".config" / "opencode" / "opencode.json").write_text(
                json.dumps(config(port, case))
            )
            env = {
                "HOME": str(home),
                "PWD": str(work),
                "PATH": f"{Path(opencode).parent}:/usr/bin:/bin",
                "ROOTSH_PROBE_MODE": case.mode,
                "ROOTSH_PROBE_LOG": str(log),
            }
            argv = [opencode, "run", "--standalone", "--format", "json", "-m", "probe/m"]
            argv += ["--auto"] if case.auto else []
            try:
                done = subprocess.run(
                    [*argv, "Create the marker."], cwd=work, env=env, text=True,
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=RUN_TIMEOUT_S,
                )  # fmt: skip
                code, out, err = done.returncode, done.stdout, done.stderr
            except subprocess.TimeoutExpired as exc:
                code, out, err = None, str(exc.stdout or ""), str(exc.stderr or "")
        return {
            "case": case.name,
            "ran": marker.exists() or script.fetched,
            "exit": code,
            "hooks": sorted(set(log.read_text().split())) if log.exists() else [],
            "tool_result": script.tool_results[0][:300] if script.tool_results else None,
            "offered": script.offered_tools,
            "tail": (out + err)[-400:].replace(str(root), "<case>"),
        }
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(names: list[str]) -> None:
    chosen = [c for c in CASES if not names or c.name in names]
    results = []
    for case in chosen:
        results.append(run(case))
        print(json.dumps(results[-1]), flush=True)
    if not names:
        version = subprocess.run(
            ["opencode", "--version"], capture_output=True, text=True, check=True
        ).stdout.strip()
        target = HERE / "results" / "opencode.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps({"version": version, "cases": results}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
