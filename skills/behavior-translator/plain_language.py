#!/usr/bin/env python3
"""Detect code in text that a non-technical person is about to read."""

from __future__ import annotations

import re
from typing import Any, List

_FENCE = '`' * 3

_URL = re.compile(r'https?://\S+')
_GOODBOY_COMMAND = re.compile(r'`/goodboy:[a-z-]+`')
_FENCE_LANGUAGE = re.compile(r'(?m)^\s*' + _FENCE + r'[ \t]*([\w+#.-]+)')
_PLAIN_FENCES = {'text', 'txt', 'plain', 'plaintext', 'gherkin'}

_SHELL_TOOLS = (
    'npm|npx|pip3?|git|sudo|cd|mkdir|curl|python3?|node|docker|brew|yarn|'
    'pnpm|chmod|touch|rm|ls|cat|grep'
)
_CODE_FILE_TYPES = (
    'py|js|mjs|cjs|ts|tsx|jsx|json|ya?ml|sh|rb|rs|java|kt|swift|cpp|css|'
    'scss|html?|sql|toml|lock|env|feature|md|xml|ini|cfg|php|vue'
)
_CODE_FOLDERS = (
    'src|lib|app|tests?|components|node_modules|dist|build|docs|hooks|'
    'scripts|public|bin|pkg|cmd|internal|utils|services|models'
)

_SIGNS = [
    ('text in code formatting', re.compile(r'`[^`\n]+`')),
    ('a line of program code', re.compile(
        r'(?m)^\s*(?:'
        r'import\s+[\w.]+(?:\s+as\s+\w+)?\s*;?\s*$'
        r'|import\s+.+\s+from\s+[\'"]'
        r'|from\s+[\w.]+\s+import\s'
        r'|def\s+\w+\s*\('
        r'|class\s+\w+\s*[:({]'
        r'|(?:async\s+)?function\s*\w*\s*\('
        r'|(?:const|let|var)\s+\w+\s*='
        r'|#include\b'
        r')'
    )),
    ('a database query', re.compile(
        r'\b(?:SELECT\s.+\sFROM|INSERT\s+INTO|DELETE\s+FROM|UPDATE\s+\w+\s+SET'
        r'|CREATE\s+TABLE)\b'
    )),
    ('a terminal command', re.compile(
        r'(?m)^\s*(?:\$\s+)?(?:' + _SHELL_TOOLS + r')\s+[\w./~-]'
    )),
    ('a program call', re.compile(
        r'\b[A-Za-z_]\w*\.[A-Za-z_]\w*\(|\b[A-Za-z_]\w*\(\)'
    )),
    ('an internal name', re.compile(r'\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b')),
    ('program symbols', re.compile(
        r'=>|===|!==|&&|\|\||</\w+>|<\w+(?:\s+[\w-]+=[^>]*)?/?>|\);|\)\s*\{'
    )),
    ('a file name', re.compile(
        r'(?<![\w/])[\w./-]*\w\.(?:' + _CODE_FILE_TYPES + r')\b'
    )),
    ('a folder path', re.compile(
        r'(?<![\w/])(?:~|\.{1,2})?/?(?:' + _CODE_FOLDERS + r')/[\w.-]'
        r'|(?<![\w/])(?:~|\.{1,2})/[\w.-]'
    )),
    ('a raw error message', re.compile(
        r'Traceback \(most recent call last\)'
        r'|\b[A-Z][A-Za-z]*(?:Error|Exception)\b'
        r'|\bE(?:CONNREFUSED|NOENT|ACCES|ADDRINUSE|TIMEDOUT|PERM|EXIST|PIPE)\b'
        r'|\bat\s+\S+\s+\(\S+:\d+(?::\d+)?\)'
        r'|\bline \d+, in \w+'
        r'|\bexit code \d+'
        r'|\b(?:HTTP|status(?: code)?)\s*[1-5]\d\d\b'
    )),
]


def _as_text(value: Any) -> str:
    if value is None:
        return ''
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return '\n'.join(_as_text(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return '\n'.join(_as_text(v) for v in value)
    return str(value)


def find_code(value: Any) -> List[str]:
    """Return plain-language names of the kinds of code found in *value*."""
    text = _as_text(value)
    if not text.strip():
        return []

    found = []
    languages = {m.lower() for m in _FENCE_LANGUAGE.findall(text)}
    if languages - _PLAIN_FENCES:
        found.append('a block of program code')

    text = text.replace(_FENCE, '')
    text = _URL.sub('', text)
    text = _GOODBOY_COMMAND.sub('', text)

    for label, pattern in _SIGNS:
        if pattern.search(text):
            found.append(label)
    return found
