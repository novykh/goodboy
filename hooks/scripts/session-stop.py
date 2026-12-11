#!/usr/bin/env python3
"""
goodboy Stop hook: runs each time the agent finishes a reply.

While goodboy is on it sends the reply back to be redone when:
  - the reply contains code, or
  - an agreed behavior is not working and the agent has not been told, or
  - the reply says something works that the real check does not back up.

The check is re-run first whenever the project changed since the last one.

Exit code: always 0 (blocking is done with a JSON decision)
"""

import json
import re
import sys

from goodboy_common import (
    find_code, mode_active, project_dir, read_input, read_state, write_state,
)

from check import list_scenarios, load_status, run_check, summary_text

MAX_BLOCKS_IN_A_ROW = 3

CLAIMS_SUCCESS = re.compile(
    r'\b(?:works?|working|done|fixed|finished|ready|passing|completed?|all set)\b'
    r'|[✓✅]',
    re.IGNORECASE,
)
ADMITS_UNCHECKED = re.compile(
    r"\b(?:not|n't|never)\s+(?:yet\s+)?(?:been\s+)?(?:checked|verified|working|done|finished|ready)\b"
    r'|\bstill\s+(?:broken|failing)\b',
    re.IGNORECASE,
)


def current_status(root: str) -> dict:
    status = load_status(root)
    changed_at = read_state(root, 'changed.json').get('at', 0)
    if status is None or changed_at > status.get('checked_at', 0):
        status = run_check(root)
    return status


def reason_to_continue(root: str, session: dict, reply: str) -> str:
    signs = find_code(reply)
    if signs:
        return (
            'The user does not read code, and your last reply contained '
            f'{", ".join(signs)}. Say it again in plain language: what '
            'people see and experience. No code, no code formatting, no '
            'file names, no commands, no error text.'
        )

    if not list_scenarios(root):
        return ''

    status = current_status(root)
    counts = status['counts']
    facts = summary_text(status)

    if counts['failing'] and session.get('told') != status.get('checked_at'):
        session['told'] = status.get('checked_at')
        return (
            f'{facts}\nFix what is not working, or tell the user plainly, '
            'in everyday language, that it is not working yet. Do not say '
            'it works.'
        )

    unproven = counts['failing'] + counts['unverified']
    if unproven and CLAIMS_SUCCESS.search(reply) and not ADMITS_UNCHECKED.search(reply):
        return (
            f'{facts}\nYour reply says something works or is done, but the '
            'real check does not back that up. Make the unchecked behaviors '
            'checkable and run the check, or tell the user plainly which '
            'behaviors are not working or not checked yet.'
        )
    return ''


def main() -> None:
    hook_input = read_input()
    root = project_dir(hook_input)
    if not mode_active(root):
        return

    reply = hook_input.get('last_assistant_message')
    reply = reply if isinstance(reply, str) else ''
    session_id = str(hook_input.get('session_id', ''))

    sessions = read_state(root, 'sessions.json')
    session = sessions.get(session_id)
    session = session if isinstance(session, dict) else {}

    reason = ''
    if session.get('blocks', 0) < MAX_BLOCKS_IN_A_ROW:
        reason = reason_to_continue(root, session, reply)

    session['blocks'] = session.get('blocks', 0) + 1 if reason else 0
    write_state(root, 'sessions.json', {session_id: session})

    if reason:
        print(json.dumps({'decision': 'block', 'reason': reason}))


if __name__ == '__main__':
    main()
    sys.exit(0)
