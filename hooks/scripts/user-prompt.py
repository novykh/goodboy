#!/usr/bin/env python3
"""
goodboy UserPromptSubmit hook.

Switches goodboy on when the user asks for it, and restates the rules to
the agent on every message while it is on. Plain text printed here is added
to what the agent reads.

Exit code: always 0
"""

import re
import sys

from goodboy_common import RULES, activate, ignore_locally, mode_active, project_dir, read_input

ACTIVATION = re.compile(
    r"/goodboy:start\b|\bgoodboy\b|\bbe\s+a\s+good\s+boy\b"
    r"|\bi\s+(?:don'?t|do\s+not)\s+know\s+code\b",
    re.IGNORECASE,
)
ASKS_FOR_CODE = re.compile(
    r'\b(?:show|see|give|paste|print|read)\b.{0,30}\b(?:code|source|diff|script)\b',
    re.IGNORECASE,
)


def main() -> None:
    hook_input = read_input()
    root = project_dir(hook_input)
    prompt = hook_input.get('prompt')
    prompt = prompt if isinstance(prompt, str) else ''

    if mode_active(root):
        # /goodboy:start may have written the switch file itself.
        ignore_locally(root)
    elif ACTIVATION.search(prompt):
        activate(root)
    else:
        return

    print(RULES)
    if ASKS_FOR_CODE.search(prompt):
        print(
            'They asked to see code. Do not show any. Say kindly that goodboy '
            'keeps code out of sight, then offer a plain-language walkthrough '
            'or a picture of what it does.'
        )


if __name__ == '__main__':
    main()
    sys.exit(0)
