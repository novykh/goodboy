#!/usr/bin/env python3
"""Unit tests for skills/behavior-translator/plain_language.py"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), '..', 'skills', 'behavior-translator'),
)
from plain_language import find_code

FENCE = '`' * 3


class TestFlagsCode(unittest.TestCase):

    def assert_flagged(self, text):
        self.assertTrue(find_code(text), f'not flagged: {text!r}')

    def test_inline_code_span(self):
        self.assert_flagged('I updated the `cancelSubscription` part.')

    def test_language_fence(self):
        self.assert_flagged(f'{FENCE}python\nprint("hi")\n{FENCE}')

    def test_import_line(self):
        self.assert_flagged('import os')

    def test_import_survives_behavioral_words(self):
        self.assert_flagged('import os\n# runs when the page should load, then stops')

    def test_from_import(self):
        self.assert_flagged('from stripe import Customer')

    def test_function_definition(self):
        self.assert_flagged('def send_email(user):')

    def test_javascript_declaration(self):
        self.assert_flagged('const total = price * 2')

    def test_method_call(self):
        self.assert_flagged('It calls user.save() and stops.')

    def test_bare_call(self):
        self.assert_flagged('The cancelSubscription() step runs first.')

    def test_snake_case_name(self):
        self.assert_flagged('The billing_period_end value is wrong.')

    def test_arrow_function(self):
        self.assert_flagged('items.map(x => x * 2)')

    def test_file_name(self):
        self.assert_flagged('I changed email.ts to fix it.')

    def test_folder_path(self):
        self.assert_flagged('Look in src/services for it.')

    def test_error_name(self):
        self.assert_flagged('It failed with AssertionError: expected 5')

    def test_connection_error_code(self):
        self.assert_flagged('Error: ECONNREFUSED 127.0.0.1:5432')

    def test_stack_trace(self):
        self.assert_flagged('Traceback (most recent call last):')

    def test_shell_command(self):
        self.assert_flagged('npm install express')

    def test_sql(self):
        self.assert_flagged('SELECT name FROM customers WHERE id = 3')

    def test_html_tag(self):
        self.assert_flagged('Wrap it in <div class="box"></div>')

    def test_non_string_input(self):
        self.assertEqual(find_code(None), [])
        self.assertTrue(find_code(['import os']))


class TestAllowsPlainLanguage(unittest.TestCase):

    def assert_clean(self, text):
        self.assertEqual(find_code(text), [], f'wrongly flagged: {text!r}')

    def test_plain_sentence(self):
        self.assert_clean(
            'When a customer cancels, they keep access until the month ends.'
        )

    def test_word_flow_in_plain_fence(self):
        self.assert_clean(
            f'{FENCE}\n'
            '[Customer clicks "Cancel"]\n'
            '  → [Show confirmation: "Are you sure?"]\n'
            '    → yes → [Customer keeps full access]\n'
            '    -> no -> [Return to settings page]\n'
            f'{FENCE}'
        )

    def test_gherkin(self):
        self.assert_clean(
            'Feature: Signup\n'
            '  Scenario: New visitor signs up\n'
            '    Given a visitor on the signup page\n'
            '    When they enter a valid email\n'
            '    Then they see "Welcome!"\n'
        )

    def test_preview_link(self):
        self.assert_clean('Open http://localhost:3000/signup.html to try it.')

    def test_goodboy_command(self):
        self.assert_clean('Type `/goodboy:status` to see what is working.')

    def test_import_as_plain_verb(self):
        self.assert_clean('You can import your contacts from a spreadsheet.')

    def test_slashes_in_prose(self):
        self.assert_clean('They answer yes/no and pick a plan and/or an add-on.')

    def test_numbers_and_percent(self):
        self.assert_clean('3 of 5 behaviors are working (60%).')

    def test_table(self):
        self.assert_clean(
            '| Before | After |\n|---|---|\n| Locked out | Keeps access |'
        )

    def test_brand_names(self):
        self.assert_clean('It works on iPhone and macOS.')


if __name__ == '__main__':
    unittest.main(verbosity=2)
