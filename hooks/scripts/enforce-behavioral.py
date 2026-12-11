#!/usr/bin/env python3
"""
goodboy PreToolUse gate.

While goodboy is on, nothing the user reads may contain code:
  - behavior files (.feature) must be complete and code-free
  - notes saved under docs/goodboy/ must be code-free
  - questions put to the user must be code-free
Program files are the thing being built, so they are never gated.

Exit codes:
  0 — allow
  2 — deny (the reason goes to the agent on stderr)
"""

import json
import os
import re
import sys

from goodboy_common import find_code, mode_active, project_dir, read_input

WRITE_TOOLS = ('Write', 'Edit', 'MultiEdit')


def deny(reason: str) -> None:
    print(json.dumps({
        'hookSpecificOutput': {
            'hookEventName': 'PreToolUse',
            'permissionDecision': 'deny',
            'permissionDecisionReason': reason,
        }
    }))
    print(reason, file=sys.stderr)
    sys.exit(2)


def is_valid_gherkin(content: str) -> bool:
    has_feature = bool(re.search(r'^\s*Feature:', content, re.MULTILINE))
    has_scenario = bool(re.search(
        r'^\s+(?:Scenario|Scenario Outline|Example):', content, re.MULTILINE
    ))
    return has_feature and has_scenario


def written_texts(tool_input: dict) -> list:
    texts = [tool_input.get('content'), tool_input.get('new_string')]
    edits = tool_input.get('edits')
    if isinstance(edits, list):
        texts.extend(e.get('new_string') for e in edits if isinstance(e, dict))
    return [t for t in texts if t]


def is_goodboy_note(file_path: str) -> bool:
    path = file_path.replace(os.sep, '/').lower()
    return 'docs/goodboy/' in path and path.endswith(('.md', '.txt'))


def code_reason(where: str, signs: list) -> str:
    return (
        f'{where} must be in plain language, but it contains '
        f'{", ".join(signs)}. Rewrite it as what people see and experience: '
        'no code, no file names, no commands, no internal names.'
    )


def main() -> None:
    hook_input = read_input()
    if not mode_active(project_dir(hook_input)):
        return

    tool_name = hook_input.get('tool_name')
    tool_input = hook_input.get('tool_input')
    if not isinstance(tool_input, dict):
        return

    if tool_name == 'AskUserQuestion':
        signs = find_code(tool_input)
        if signs:
            deny(code_reason('A question for the user', signs))
        return

    if tool_name not in WRITE_TOOLS:
        return

    file_path = tool_input.get('file_path')
    file_path = file_path if isinstance(file_path, str) else ''
    texts = written_texts(tool_input)

    if file_path.lower().endswith('.feature'):
        content = tool_input.get('content')
        if tool_name == 'Write' and not (
            isinstance(content, str) and is_valid_gherkin(content)
        ):
            deny(
                'A behavior file must be written in plain language with a '
                '"Feature:" line and at least one "Scenario:" made of '
                'Given / When / Then steps. Fix the format and try again.'
            )
        signs = find_code(texts)
        if signs:
            deny(code_reason('A behavior file', signs))
    elif is_goodboy_note(file_path):
        signs = find_code(texts)
        if signs:
            deny(code_reason('A note the user will read', signs))


if __name__ == '__main__':
    main()
    sys.exit(0)
