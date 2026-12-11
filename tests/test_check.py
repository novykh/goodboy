#!/usr/bin/env python3
"""Tests for skills/behavior-translator/check.py — statuses come from real runs."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

MODULE_DIR = os.path.join(
    os.path.dirname(__file__), '..', 'skills', 'behavior-translator'
)
sys.path.insert(0, MODULE_DIR)
import check
from plain_language import find_code

FEATURE = """\
Feature: Signup
  New visitors can create an account.

  Scenario: New visitor signs up
    Given a visitor on the signup page
    When they enter a valid email
    Then they see "Welcome!"

  Scenario: Email already used
    Given a visitor on the signup page
    When they enter an email that is taken
    Then they see "You already have an account"

  Scenario Outline: Weak password
    Given a visitor on the signup page
    When they enter the password "<password>"
    Then they see "Pick a stronger password"

    Examples:
      | password |
      | 123      |
      | abc      |
"""


def step(status):
    return {'keyword': 'Then', 'name': 'they see "Welcome!"',
            'result': {'status': status,
                       'error_message': 'AssertionError: x != y'}}


def element(name, statuses):
    return {'type': 'scenario', 'name': name,
            'steps': [step(s) for s in statuses]}


class FakeRunner:
    def __init__(self, name='behave', features=None, broken=False):
        self.name = name
        self.features = features
        self.broken = broken

    def detect(self):
        return self.name

    def run_directory(self, name):
        if self.broken:
            raise RuntimeError('boom')
        return self.features


class CheckTestBase(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.behaviors = os.path.join(self.root, 'docs', 'goodboy', 'behaviors')
        os.makedirs(self.behaviors)
        with open(os.path.join(self.behaviors, 'signup.feature'), 'w') as f:
            f.write(FEATURE)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def statuses(self, result):
        return {b['scenario']: b['status'] for b in result['behaviors']}


class TestListScenarios(CheckTestBase):

    def test_reads_every_scenario_from_the_files(self):
        names = [s['scenario'] for s in check.list_scenarios(self.root)]
        self.assertEqual(
            names, ['New visitor signs up', 'Email already used', 'Weak password']
        )

    def test_no_behaviors_folder(self):
        self.assertEqual(check.list_scenarios(tempfile.mkdtemp()), [])

    def test_unreadable_file_is_skipped(self):
        with open(os.path.join(self.behaviors, 'bad.feature'), 'wb') as f:
            f.write(b'\xff\xfe\x00broken')
        self.assertEqual(len(check.list_scenarios(self.root)), 3)


class TestRunCheck(CheckTestBase):

    def run_with(self, elements, **kw):
        features = [{'name': 'Signup', 'elements': elements}]
        return check.run_check(self.root, FakeRunner(features=features, **kw))

    def test_statuses_come_from_the_run(self):
        result = self.run_with([
            element('New visitor signs up', ['passed', 'passed']),
            element('Email already used', ['passed', 'failed']),
            element('Weak password -- @1.1 ', ['passed']),
            element('Weak password -- @1.2 ', ['passed']),
        ])
        self.assertEqual(self.statuses(result), {
            'New visitor signs up': 'passing',
            'Email already used': 'failing',
            'Weak password': 'passing',
        })
        self.assertEqual(
            result['counts'], {'passing': 2, 'failing': 1, 'unverified': 0}
        )

    def test_undefined_steps_are_not_passing(self):
        result = self.run_with([
            element('New visitor signs up', ['passed', 'undefined']),
            element('Email already used', ['skipped']),
            element('Weak password -- @1.1 ', []),
        ])
        self.assertEqual(set(self.statuses(result).values()), {'unverified'})

    def test_scenario_missing_from_run_is_unverified(self):
        result = self.run_with([element('New visitor signs up', ['passed'])])
        self.assertEqual(self.statuses(result)['Email already used'], 'unverified')

    def test_outline_fails_if_any_row_fails(self):
        result = self.run_with([
            element('Weak password -- @1.1 ', ['passed']),
            element('Weak password -- @1.2 ', ['failed']),
        ])
        self.assertEqual(self.statuses(result)['Weak password'], 'failing')

    def test_no_runner_means_nothing_is_passing(self):
        result = check.run_check(self.root, FakeRunner(name=None))
        self.assertEqual(result['problem'], 'no_runner')
        self.assertEqual(result['counts']['passing'], 0)
        self.assertEqual(result['counts']['unverified'], 3)

    def test_broken_run_means_nothing_is_passing(self):
        result = check.run_check(self.root, FakeRunner(broken=True))
        self.assertEqual(result['problem'], 'run_failed')
        self.assertEqual(result['counts']['passing'], 0)

    def test_unparseable_run_means_nothing_is_passing(self):
        result = check.run_check(self.root, FakeRunner(features=None))
        self.assertEqual(result['problem'], 'run_failed')
        self.assertEqual(result['counts']['passing'], 0)

    def test_result_is_saved_and_reloaded(self):
        self.run_with([element('New visitor signs up', ['passed'])])
        path = os.path.join(self.root, 'docs', 'goodboy', 'status.json')
        self.assertTrue(os.path.isfile(path))
        loaded = check.load_status(self.root)
        self.assertEqual(loaded['counts']['passing'], 1)
        self.assertIn('checked_at', loaded)

    def test_load_status_without_a_run(self):
        self.assertIsNone(check.load_status(self.root))

    def test_load_status_with_damaged_file(self):
        path = os.path.join(self.root, 'docs', 'goodboy', 'status.json')
        with open(path, 'w') as f:
            f.write('{nope')
        self.assertIsNone(check.load_status(self.root))


class TestSummary(CheckTestBase):

    def test_summary_is_plain_language(self):
        features = [{'name': 'Signup', 'elements': [
            element('New visitor signs up', ['passed']),
            element('Email already used', ['passed', 'failed']),
        ]}]
        result = check.run_check(self.root, FakeRunner(features=features))
        text = check.summary_text(result)
        self.assertEqual(find_code(text), [])
        self.assertNotIn('AssertionError', text)
        self.assertIn('1 working', text)
        self.assertIn('1 not working', text)
        self.assertIn('1 not checked', text)
        self.assertIn('Email already used', text)

    def test_summary_when_nothing_can_be_checked(self):
        result = check.run_check(self.root, FakeRunner(name=None))
        text = check.summary_text(result)
        self.assertIn('not checked', text)
        self.assertNotIn('✓', text)

    def test_summary_with_no_behaviors(self):
        result = check.run_check(tempfile.mkdtemp(), FakeRunner())
        self.assertIn('No behaviors', check.summary_text(result))


class TestCommandLine(CheckTestBase):

    def test_prints_summary_and_saves_status(self):
        env = dict(os.environ, PATH='/usr/bin:/bin')
        proc = subprocess.run(
            [sys.executable, os.path.join(MODULE_DIR, 'check.py'), self.root],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('not checked', proc.stdout)
        self.assertEqual(find_code(proc.stdout), [])
        self.assertTrue(os.path.isfile(
            os.path.join(self.root, 'docs', 'goodboy', 'status.json')
        ))

    def test_dashboard_flag_writes_the_page(self):
        env = dict(os.environ, PATH='/usr/bin:/bin')
        proc = subprocess.run(
            [sys.executable, os.path.join(MODULE_DIR, 'check.py'),
             self.root, '--dashboard'],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        page = os.path.join(self.root, 'docs', 'goodboy', 'dashboard.html')
        self.assertTrue(os.path.isfile(page))
        with open(page) as f:
            html = f.read()
        self.assertIn('Signup', html)
        self.assertIn('3 not checked', html)


@unittest.skipUnless(shutil.which('behave'), 'behave is not installed')
class TestWithRealBehave(CheckTestBase):

    def test_real_run_separates_working_broken_and_unchecked(self):
        steps = os.path.join(self.behaviors, 'steps')
        os.makedirs(steps)
        with open(os.path.join(steps, 'signup_steps.py'), 'w') as f:
            f.write(
                'from behave import given, when, then\n'
                '@given("a visitor on the signup page")\n'
                'def visitor(context): context.page = "signup"\n'
                '@when("they enter a valid email")\n'
                'def valid(context): context.message = "Welcome!"\n'
                '@when("they enter an email that is taken")\n'
                'def taken(context): context.message = "Oops"\n'
                '@then(\'they see "{text}"\')\n'
                'def sees(context, text): assert context.message == text\n'
            )
        result = check.run_check(self.root)
        self.assertEqual(self.statuses(result), {
            'New visitor signs up': 'passing',
            'Email already used': 'failing',
            'Weak password': 'unverified',
        })
        self.assertEqual(find_code(check.summary_text(result)), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
