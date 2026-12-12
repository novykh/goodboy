#!/usr/bin/env python3
"""
goodboy MessageDisplay hook: runs while a reply is drawn on screen.

While goodboy is on, lines with code are left off the screen and a short
note stands in for them; the Stop hook then asks for the plain version.
This only changes what is shown. The agent and the transcript keep the
original text.

Exit code: always 0 (no output means the text shows unchanged)
"""

import json
import os
import re
import sys

from goodboy_common import (
    find_code, mode_active, project_dir, read_input, read_state, state_dir,
    write_state,
)

FENCE = '`' * 3
PLACEHOLDER = '(saying this part more simply below)\n'


def state_name(message_id: object) -> str:
    safe = re.sub(r'[^\w-]', '', str(message_id))[:64] or 'unknown'
    return f'display-{safe}.json'


def screen(delta: str, state: dict) -> str:
    shown = []
    for line in delta.splitlines(keepends=True):
        is_fence = line.strip().startswith(FENCE)
        if state.get('in_block'):
            hide = True
            state['in_block'] = not is_fence
        elif is_fence and find_code(line):
            hide = True
            state['in_block'] = True
        else:
            hide = bool(find_code(line))

        if not hide:
            shown.append(line)
        elif not state.get('hidden'):
            shown.append(PLACEHOLDER)
        state['hidden'] = hide
    return ''.join(shown)


def main() -> None:
    hook_input = read_input()
    root = project_dir(hook_input)
    delta = hook_input.get('delta')
    if not isinstance(delta, str) or not mode_active(root):
        return

    name = state_name(hook_input.get('message_id'))
    state = read_state(root, name) if hook_input.get('index', 0) else {}
    shown = screen(delta, state)

    if hook_input.get('final', True):
        try:
            os.remove(os.path.join(state_dir(root), name))
        except OSError:
            pass
    else:
        write_state(root, name, state)

    if shown != delta:
        print(json.dumps({'displayContent': shown}))


if __name__ == '__main__':
    main()
    sys.exit(0)
