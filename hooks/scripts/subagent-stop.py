#!/usr/bin/env python3
"""
goodboy SubagentStop hook.

While goodboy is on, reminds the agent that a helper's report is for the
agent only and must be translated before the user sees any of it.

Exit code: always 0
"""

import sys

from goodboy_common import add_context, mode_active, project_dir, read_input


def main() -> None:
    hook_input = read_input()
    if not mode_active(project_dir(hook_input)):
        return
    add_context('SubagentStop', (
        'A helper just finished. Its report is for you only. Pass on what '
        'matters to the user in plain language: no code, no file names, '
        'no jargon.'
    ))


if __name__ == '__main__':
    main()
    sys.exit(0)
