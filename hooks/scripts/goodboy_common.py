#!/usr/bin/env python3
"""Shared helpers for the goodboy hook scripts."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from typing import Any, Dict

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
TRANSLATOR_DIR = os.path.normpath(
    os.path.join(SCRIPTS_DIR, '..', '..', 'skills', 'behavior-translator')
)
sys.path.insert(0, TRANSLATOR_DIR)

from plain_language import find_code  # noqa: E402,F401

MARKER = '.behavior-first-mode'
CHECK_COMMAND = f'python3 "{os.path.join(TRANSLATOR_DIR, "check.py")}"'

RULES = (
    'goodboy is on. The person you are talking to does not read code. '
    'In everything they can see (your replies, your questions, saved '
    'behavior files) use plain everyday language: no code, no code '
    'formatting, no file or folder names, no commands, no error text, '
    'no internal names. Describe what people see and experience, and use '
    'word pictures (flows, trees, tables, funnels, timelines) when they help. '
    'Every number, status and picture must come from the real project or a '
    'real check run. Never invent them; say "not checked yet" when you have '
    'not checked. Before you say anything works, run the behavior check: '
    f'{CHECK_COMMAND} (add --dashboard to refresh the overview page). '
    'If they ask to see code, do not show it; offer a plain-language '
    'walkthrough or a picture instead.'
)


def read_input() -> Dict[str, Any]:
    try:
        data = json.loads(sys.stdin.read())
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def project_dir(hook_input: Dict[str, Any]) -> str:
    root = os.environ.get('CLAUDE_PROJECT_DIR') or hook_input.get('cwd')
    return root if isinstance(root, str) and root else os.getcwd()


def mode_active(root: str) -> bool:
    return os.path.exists(os.path.join(root, MARKER))


def activate(root: str) -> None:
    try:
        open(os.path.join(root, MARKER), 'a').close()
    except OSError:
        pass


def state_dir(root: str) -> str:
    folder = os.environ.get('GOODBOY_STATE_DIR')
    if not folder:
        key = hashlib.sha1(os.path.abspath(root).encode()).hexdigest()[:12]
        folder = os.path.join(tempfile.gettempdir(), f'goodboy-{key}')
    os.makedirs(folder, exist_ok=True)
    return folder


def read_state(root: str, name: str) -> Dict[str, Any]:
    try:
        with open(os.path.join(state_dir(root), name)) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(root: str, name: str, data: Dict[str, Any]) -> None:
    try:
        with open(os.path.join(state_dir(root), name), 'w') as f:
            json.dump(data, f)
    except OSError:
        pass


def add_context(event: str, text: str) -> None:
    print(json.dumps({
        'hookSpecificOutput': {'hookEventName': event, 'additionalContext': text}
    }))
