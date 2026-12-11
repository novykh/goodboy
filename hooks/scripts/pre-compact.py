#!/usr/bin/env python3
"""
goodboy PreCompact hook.

While goodboy is on, asks for the rules and the agreed behaviors to be kept
when the conversation is compressed. Plain text printed here becomes part of
the instructions for the summary.

Exit code: always 0
"""

import sys

from goodboy_common import RULES, mode_active, project_dir, read_input

from check import list_scenarios


def main() -> None:
    hook_input = read_input()
    root = project_dir(hook_input)
    if not mode_active(root):
        return

    print('Keep this in the summary, word for word:')
    print(RULES)

    counts = {}
    for scenario in list_scenarios(root):
        counts[scenario['feature']] = counts.get(scenario['feature'], 0) + 1
    if counts:
        print('Behaviors the user has already agreed (do not ask again):')
        for feature, total in counts.items():
            print(f'- {feature}: {total} scenario(s)')


if __name__ == '__main__':
    main()
    sys.exit(0)
