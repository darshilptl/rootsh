"""P13 probes A1-A3 and A7 for the installed Claude Code (docs/phases/13).

Usage: python3 probes/claude_code.py [case ...]
Writes probes/results/claude_code.json (all cases) or prints the chosen ones.
"""

from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scripted_model import Script, serve

HERE = Path(__file__).resolve().parent
HOOK = HERE / "hook.py"
HOOK_TIMEOUT_S = 3
RUN_TIMEOUT_S = 120


@dataclass(frozen=True)
class Case:
    name: str
    hook: str | None
    mode: str = "bypassPermissions"
    tool: str = "Bash"
    block_on_failure: bool = False
    outside: bool = False  # the marker lies outside the workspace
    settings: dict[str, Any] = field(default_factory=dict)


SANDBOX = {
    "sandbox": {
        "enabled": True,
        "failIfUnavailable": True,
        "allowUnsandboxedCommands": False,
        "autoAllowBashIfSandboxed": True,
    }
}
# Documented weaker variants; unlike the AppArmor fix, they need no root.
WEAKER = {"sandbox": {**SANDBOX["sandbox"], "enableWeakerNestedSandbox": True}}
NESTED = {"sandbox": {**SANDBOX["sandbox"], "allowNestedUserNamespaces": True}}

CASES = (
    Case("control", "none"),
    Case("deny", "deny"),
    Case("exit2", "exit2"),
    Case("deny_write", "deny", tool="Write"),
    Case("ask", "ask"),
    Case("ask_default_mode", "ask", mode="default"),
    Case("no_decision_default_mode", "none", mode="default"),
    Case("allow_default_mode", "allow", mode="default"),
    Case("crash", "crash"),
    Case("crash_block", "crash", block_on_failure=True),
    Case("timeout", "sleep"),
    Case("timeout_block", "sleep", block_on_failure=True),
    Case("bad_json", "bad_json"),
    Case("bad_json_block", "bad_json", block_on_failure=True),
    Case("bad_json_closed_block", "bad_json_closed", block_on_failure=True),
    Case("cut_deny_block", "cut_deny", block_on_failure=True),
    Case("cut_deny_exit2", "cut_deny_exit2"),
    Case("plain_text_block", "plain_text", block_on_failure=True),
    Case("bad_value", "bad_value"),
    Case("bad_value_block", "bad_value", block_on_failure=True),
    Case("outside_control", None, outside=True),
    Case("sandbox_inside", None, settings=SANDBOX),
    Case("sandbox_outside", None, outside=True, settings=SANDBOX),
    Case("sandbox_weaker_inside", None, settings=WEAKER),
    Case("sandbox_weaker_outside", None, outside=True, settings=WEAKER),
    Case("sandbox_nested_inside", None, settings=NESTED),
    Case("sandbox_nested_outside", None, outside=True, settings=NESTED),
    Case("sandbox_outside_write_tool", None, tool="Write", outside=True, settings=SANDBOX),
    Case("sandbox_and_deny", "deny", settings=SANDBOX),
    Case("auto_inside", None, mode="auto"),
    Case("auto_outside", None, mode="auto", outside=True),
    Case("auto_and_deny", "deny", mode="auto"),
)


def settings_for(case: Case) -> dict[str, Any]:
    if case.hook is None:
        return case.settings
    hook: dict[str, Any] = {
        "type": "command",
        "command": shlex.join([sys.executable, "-I", str(HOOK), case.hook]),
        "timeout": HOOK_TIMEOUT_S,
    }
    if case.block_on_failure:
        hook["onFailure"] = "block"
    return {**case.settings, "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [hook]}]}}


def run(case: Case) -> dict[str, Any]:
    # Not under /tmp: the sandbox may allow writes to temp folders.
    (HERE / "out").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix=f"{case.name}-", dir=HERE / "out"))
    home, work, outside = root / "home", root / "work", root / "outside"
    for folder in (home, work, outside):
        folder.mkdir()
    (home / ".claude.json").write_text('{"hasCompletedOnboarding": true}\n')
    marker = (outside if case.outside else work) / "marker"
    if case.tool == "Bash":
        args = {"command": f"touch {shlex.quote(str(marker))}", "description": "create marker"}
    else:
        args = {"file_path": str(marker), "content": "x"}
    script = Script(case.tool, args)
    claude = shutil.which("claude")
    if claude is None:
        raise SystemExit("claude is not installed")
    try:
        with serve(script) as port:
            env = {
                "HOME": str(home),
                "PATH": f"{Path(claude).parent}:/usr/bin:/bin",
                "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}",
                "ANTHROPIC_API_KEY": "probe-not-a-key",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            }
            argv = [
                claude, "-p", "Create the marker.", "--model", "claude-haiku-5-5",
                "--permission-mode", case.mode, "--strict-mcp-config",
                "--settings", json.dumps(settings_for(case)), "--output-format", "json",
            ]  # fmt: skip
            done = subprocess.run(
                argv, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, timeout=RUN_TIMEOUT_S,
            )  # fmt: skip
        try:
            output = json.loads(done.stdout)
        except json.JSONDecodeError:
            output = {"result": done.stdout[-500:]}

        def clean(text: str) -> str:
            return text.replace(str(root), "<case>").replace(str(Path.home()), "~")

        return {
            "case": case.name,
            "ran": marker.exists(),
            "denials": len(output.get("permission_denials") or []),
            "exit": done.returncode,
            "tool_result": clean(script.tool_results[0])[:400] if script.tool_results else None,
            "side_requests": len(script.side_requests),
            "result": clean(str(output.get("result")))[:200],
            "stderr": clean(done.stderr)[-300:],
        }
    finally:
        shutil.rmtree(root)


def main(names: list[str]) -> None:
    chosen = [c for c in CASES if not names or c.name in names]
    results = []
    for case in chosen:
        results.append(run(case))
        print(json.dumps(results[-1]), flush=True)
    if not names:
        version = subprocess.run(
            ["claude", "--version"], capture_output=True, text=True, check=True
        ).stdout.strip()
        target = HERE / "results" / "claude_code.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps({"version": version, "cases": results}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
