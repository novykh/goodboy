#!/usr/bin/env python3
"""
Behavior check: the only source of "working / not working / not checked".

Reads every agreed scenario from docs/goodboy/behaviors/, runs them, and
saves what actually happened to docs/goodboy/status.json. A scenario counts
as working only when a real run passed every one of its steps.

Usage:
    python3 check.py [project_dir] [--dashboard]
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plain_language import find_code  # noqa: E402
from test_runner import BehaviorTestRunner  # noqa: E402

_FEATURE = re.compile(r'^\s*Feature:\s*(.+?)\s*$', re.MULTILINE)
_SCENARIO = re.compile(
    r'^\s*(?:Scenario Outline|Scenario Template|Scenario|Example):\s*(.+?)\s*$',
    re.MULTILINE,
)
_OUTLINE_ROW = re.compile(r'\s+--\s+@.*$')


def behaviors_dir(root: str) -> str:
    return os.path.join(root, 'docs', 'goodboy', 'behaviors')


def status_path(root: str) -> str:
    return os.path.join(root, 'docs', 'goodboy', 'status.json')


def list_scenarios(root: str) -> List[Dict[str, str]]:
    """Every agreed scenario, read from the behavior files themselves."""
    folder = behaviors_dir(root)
    if not os.path.isdir(folder):
        return []

    scenarios = []
    for filename in sorted(os.listdir(folder)):
        if not filename.endswith('.feature'):
            continue
        try:
            with open(os.path.join(folder, filename), encoding='utf-8') as f:
                content = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        feature = _FEATURE.search(content)
        title = feature.group(1) if feature else filename
        for name in _SCENARIO.findall(content):
            scenarios.append({'feature': title, 'scenario': name})
    return scenarios


def _step_text(step: Dict[str, Any]) -> str:
    return f"{step.get('keyword', '').strip()} {step.get('name', '').strip()}".strip()


def _scenario_run(element: Dict[str, Any]) -> Dict[str, Any]:
    steps = element.get('steps') or []
    states = [(s.get('result') or {}).get('status') for s in steps]
    if 'failed' in states:
        failed = steps[states.index('failed')]
        return {'status': 'failing', 'stopped_at': _step_text(failed)}
    if steps and all(state == 'passed' for state in states):
        return {'status': 'passing'}
    return {'status': 'unverified'}


def _runs_by_scenario(report: List[Dict[str, Any]]) -> Dict[Any, List[Dict[str, Any]]]:
    runs: Dict[Any, List[Dict[str, Any]]] = {}
    for feature in report:
        if not isinstance(feature, dict):
            continue
        for element in feature.get('elements') or []:
            if element.get('type', 'scenario') != 'scenario':
                continue
            name = _OUTLINE_ROW.sub('', str(element.get('name', ''))).strip()
            key = (str(feature.get('name', '')).strip(), name)
            runs.setdefault(key, []).append(_scenario_run(element))
    return runs


def _combine(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    failing = [r for r in runs if r['status'] == 'failing']
    if failing:
        return failing[0]
    if runs and all(r['status'] == 'passing' for r in runs):
        return {'status': 'passing'}
    return {'status': 'unverified'}


def run_check(root: str, runner: Any = None) -> Dict[str, Any]:
    """Run every agreed behavior and save what actually happened."""
    runner = runner or BehaviorTestRunner(root)
    scenarios = list_scenarios(root)
    runs: Dict[Any, List[Dict[str, Any]]] = {}
    problem = None
    runner_name = None

    if scenarios:
        runner_name = runner.detect()
        if runner_name is None:
            problem = 'no_runner'
        else:
            try:
                report = runner.run_directory(runner_name)
            except Exception:
                report = None
            if report is None:
                problem = 'run_failed'
            else:
                runs = _runs_by_scenario(report)

    behaviors = []
    for scenario in scenarios:
        outcome = _combine(runs.get((scenario['feature'], scenario['scenario']), []))
        behaviors.append({**scenario, **outcome})

    counts = {
        status: sum(1 for b in behaviors if b['status'] == status)
        for status in ('passing', 'failing', 'unverified')
    }
    result = {
        'checked_at': time.time(),
        'runner': runner_name,
        'problem': problem,
        'counts': counts,
        'behaviors': behaviors,
    }
    _save(root, result)
    return result


def _save(root: str, result: Dict[str, Any]) -> None:
    path = status_path(root)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def load_status(root: str) -> Optional[Dict[str, Any]]:
    """The last saved check, or None when there is none to trust."""
    try:
        with open(status_path(root), encoding='utf-8') as f:
            result = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(result, dict) or 'counts' not in result:
        return None
    return result


def _plain(text: str) -> str:
    return 'a behavior with a technical name' if find_code(text) else text


def _line(behavior: Dict[str, Any]) -> str:
    return f"{_plain(behavior['feature'])}: {_plain(behavior['scenario'])}"


def summary_text(result: Dict[str, Any]) -> str:
    """The check result in words a non-technical person can read."""
    behaviors = result['behaviors']
    if not behaviors:
        return 'No behaviors have been agreed yet, so there is nothing to check.'

    counts = result['counts']
    lines = [
        f"Real check result: {counts['passing']} working, "
        f"{counts['failing']} not working, "
        f"{counts['unverified']} not checked yet."
    ]
    if result.get('problem') == 'no_runner':
        lines.append(
            'Nothing could be checked: the checking tool is not set up '
            'for this project yet.'
        )
    elif result.get('problem') == 'run_failed':
        lines.append('Nothing could be checked: the check itself did not finish.')

    failing = [b for b in behaviors if b['status'] == 'failing']
    if failing:
        lines.append('Not working:')
        for b in failing:
            stopped = _plain(b.get('stopped_at', ''))
            suffix = f' (stopped at: {stopped})' if stopped else ''
            lines.append(f'  ✗ {_line(b)}{suffix}')

    unverified = [b for b in behaviors if b['status'] == 'unverified']
    if unverified:
        lines.append('Not checked yet:')
        lines.extend(f'  ? {_line(b)}' for b in unverified)

    return '\n'.join(lines)


def main(argv: List[str]) -> int:
    args = [a for a in argv if not a.startswith('--')]
    root = args[0] if args else os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd()
    result = run_check(root)
    print(summary_text(result))
    if '--dashboard' in argv:
        from visualizer import BehaviorVisualizer
        BehaviorVisualizer(root).generate_dashboard()
        print('The overview page is ready to open.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
