"""The probe hook: ignores its input and answers the way `mode` says.

Usage: hook.py <mode>   (the modes are the keys of ANSWERS, plus `sleep`)
"""

from __future__ import annotations

import json
import sys
import time


def _decision(value: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": value,
                "permissionDecisionReason": f"rootsh probe: {value}",
            }
        }
    )


# mode -> (stdout, exit code)
ANSWERS = {
    "none": ("", 0),
    "allow": (_decision("allow"), 0),
    "deny": (_decision("deny"), 0),
    "ask": (_decision("ask"), 0),
    "exit2": ("", 2),
    "crash": ("", 1),
    "bad_json": ('{"hookSpecificOutput": ', 0),
    "bad_json_closed": ('{"hookSpecificOutput": nonsense}', 0),
    "cut_deny": (_decision("deny")[:-10], 0),
    "cut_deny_exit2": (_decision("deny")[:-10], 2),
    "plain_text": ("rootsh probe: something went wrong", 0),
    "bad_value": (_decision("maybe"), 0),
}

if __name__ == "__main__":
    sys.stdin.read()
    mode = sys.argv[1]
    if mode == "sleep":
        time.sleep(30)
        sys.exit(0)
    text, code = ANSWERS[mode]
    if code:
        print(f"rootsh probe: {mode}", file=sys.stderr)
    print(text, end="")
    sys.exit(code)
