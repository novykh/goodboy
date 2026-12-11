#!/usr/bin/env python3
"""
goodboy PostToolUse hook.

While goodboy is on:
  - records that the project changed, so the next "done" needs a fresh check
  - reminds the agent to translate command output
  - reminds the agent to confirm a saved behavior in plain language

Exit code: always 0 (PostToolUse cannot block)
"""

import sys
import time

from goodboy_common import (
    add_context, mode_active, project_dir, read_input, write_state,
)

CHANGE_TOOLS = ('Write', 'Edit', 'MultiEdit', 'NotebookEdit')


def main() -> None:
    hook_input = read_input()
    root = project_dir(hook_input)
    if not mode_active(root):
        return

    tool_name = hook_input.get('tool_name')
    tool_input = hook_input.get('tool_input')
    tool_input = tool_input if isinstance(tool_input, dict) else {}

    if tool_name in CHANGE_TOOLS:
        write_state(root, 'changed.json', {'at': time.time()})

    if tool_name == 'Bash':
        add_context('PostToolUse', (
            'The command output above is for you only. Tell the user what '
            'happened in plain language: no error codes, no stack traces, '
            'no file names, no commands.'
        ))
    elif tool_name in CHANGE_TOOLS:
        file_path = tool_input.get('file_path')
        if isinstance(file_path, str) and file_path.lower().endswith('.feature'):
            add_context('PostToolUse', (
                'The behavior is saved. Tell the user it has been captured '
                'and that it has not been checked yet. They can type '
                '/goodboy:dashboard to see everything on one page.'
            ))


if __name__ == '__main__':
    main()
    sys.exit(0)
