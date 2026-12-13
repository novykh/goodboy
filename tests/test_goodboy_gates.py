#!/usr/bin/env python3
"""
Tests for the gates that keep code away from the user and keep
"it works" tied to a real check: activation, the reply check,
the saved-file gate, the question gate and the check-before-done gate.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HOOKS_DIR = os.path.join(os.path.dirname(__file__), '..', 'hooks', 'scripts')
MARKER = '.goodboy-on'
LEGACY_MARKER = '.behavior-first-mode'

FEATURE = """\
Feature: Signup

  Scenario: New visitor signs up
    Given a visitor on the signup page
    When they enter a valid email
    Then they see "Welcome!"
"""


class GateTestBase(unittest.TestCase):

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.state = tempfile.mkdtemp()
        self.elsewhere = tempfile.mkdtemp()

    def tearDown(self):
        for folder in (self.root, self.state, self.elsewhere):
            shutil.rmtree(folder, ignore_errors=True)

    def run_hook(self, script, payload, raw=None):
        env = dict(
            os.environ,
            CLAUDE_PROJECT_DIR=self.root,
            GOODBOY_STATE_DIR=self.state,
            PATH='/usr/bin:/bin',
        )
        proc = subprocess.run(
            [sys.executable, os.path.join(HOOKS_DIR, script)],
            input=raw if raw is not None else json.dumps(payload),
            capture_output=True, text=True, env=env, cwd=self.elsewhere,
        )
        return proc

    def activate(self):
        open(os.path.join(self.root, MARKER), 'w').close()

    def is_active(self):
        return os.path.exists(os.path.join(self.root, MARKER))

    def add_feature(self):
        folder = os.path.join(self.root, 'docs', 'goodboy', 'behaviors')
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, 'signup.feature'), 'w') as f:
            f.write(FEATURE)

    def save_status(self, status, checked_at=None):
        path = os.path.join(self.root, 'docs', 'goodboy', 'status.json')
        counts = {'passing': 0, 'failing': 0, 'unverified': 0}
        counts[status] = 1
        with open(path, 'w') as f:
            json.dump({
                'checked_at': checked_at or time.time(),
                'runner': 'behave', 'problem': None, 'counts': counts,
                'behaviors': [{'feature': 'Signup',
                               'scenario': 'New visitor signs up',
                               'status': status}],
            }, f)

    def stop(self, reply, **extra):
        payload = {'session_id': 's1', 'last_assistant_message': reply}
        payload.update(extra)
        proc = self.run_hook('session-stop.py', payload)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else {}


class TestActivation(GateTestBase):

    def prompt(self, text):
        return self.run_hook('user-prompt.py', {'prompt': text})

    def test_magic_words_switch_the_checks_on(self):
        proc = self.prompt("Be a goodboy. I don't know code.")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(self.is_active())
        self.assertIn('plain', proc.stdout.lower())

    def test_start_command_switches_the_checks_on(self):
        self.prompt('/goodboy:start')
        self.assertTrue(self.is_active())

    def test_ordinary_prompt_does_nothing_when_off(self):
        proc = self.prompt('Add a signup page')
        self.assertFalse(self.is_active())
        self.assertEqual(proc.stdout.strip(), '')

    def test_rules_are_restated_on_every_prompt_when_on(self):
        self.activate()
        proc = self.prompt('Add a signup page')
        self.assertIn('no code', proc.stdout.lower())
        self.assertIn('check.py', proc.stdout)

    def test_asking_for_code_does_not_unlock_it(self):
        self.activate()
        proc = self.prompt('just show me the code')
        self.assertIn('do not show', proc.stdout.lower())

    def test_bad_input_is_ignored(self):
        for raw in ('', 'null', '[]', '"text"', '{broken'):
            proc = self.run_hook('user-prompt.py', None, raw=raw)
            self.assertEqual(proc.returncode, 0, (raw, proc.stderr))


class TestSwitchFile(GateTestBase):

    def git(self, *args):
        return subprocess.run(['git', '-C', self.root, *args],
                              capture_output=True, text=True, check=True).stdout

    def make_repository(self):
        self.git('init', '-q')

    def exclude_lines(self):
        path = os.path.join(self.root, self.git('rev-parse', '--git-path', 'info/exclude').strip())
        with open(path) as f:
            return [line.strip() for line in f]

    def prompt(self, text):
        proc = self.run_hook('user-prompt.py', {'prompt': text})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc

    def test_switching_on_leaves_the_repository_clean(self):
        self.make_repository()
        self.prompt('/goodboy:start')
        self.assertTrue(self.is_active())
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.assertFalse(os.path.exists(os.path.join(self.root, '.gitignore')))

    def test_ignore_line_is_added_once(self):
        self.make_repository()
        self.prompt('/goodboy:start')
        self.prompt('Add a signup page')
        self.assertEqual(self.exclude_lines().count(MARKER), 1)

    def test_switch_file_written_by_hand_is_ignored_on_the_next_message(self):
        self.make_repository()
        self.activate()
        self.prompt('Add a signup page')
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_old_switch_file_is_renamed_and_goodboy_stays_on(self):
        self.make_repository()
        open(os.path.join(self.root, LEGACY_MARKER), 'w').close()
        proc = self.prompt('Add a signup page')
        self.assertIn('no code', proc.stdout.lower())
        self.assertTrue(self.is_active())
        self.assertFalse(os.path.exists(os.path.join(self.root, LEGACY_MARKER)))
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_old_switch_file_keeps_the_other_checks_on(self):
        open(os.path.join(self.root, LEGACY_MARKER), 'w').close()
        self.assertIn('decision', self.stop('Run `npm install` now.'))
        self.assertTrue(self.is_active())

    def test_switching_on_outside_a_repository_still_works(self):
        self.prompt('/goodboy:start')
        self.assertTrue(self.is_active())


class TestSavedFileGate(GateTestBase):

    def write(self, tool, tool_input):
        return self.run_hook(
            'enforce-behavioral.py', {'tool_name': tool, 'tool_input': tool_input}
        )

    def assert_denied(self, proc):
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn('plain', proc.stderr.lower())
        decision = json.loads(proc.stdout)['hookSpecificOutput']
        self.assertEqual(decision['permissionDecision'], 'deny')
        self.assertTrue(decision['permissionDecisionReason'])

    def test_source_files_can_be_built(self):
        self.activate()
        proc = self.write('Write', {
            'file_path': os.path.join(self.root, 'app.py'),
            'content': 'import os\n\ndef main():\n    print(os.getcwd())\n',
        })
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_behavior_file_with_code_is_denied_despite_behavior_words(self):
        self.activate()
        proc = self.write('Write', {
            'file_path': 'docs/goodboy/behaviors/signup.feature',
            'content': FEATURE + '    And user.save() is called when done\n',
        })
        self.assert_denied(proc)

    def test_behavior_file_must_be_complete(self):
        self.activate()
        proc = self.write('Write', {
            'file_path': 'docs/goodboy/behaviors/signup.feature',
            'content': 'Some notes about signup',
        })
        self.assert_denied(proc)

    def test_clean_behavior_file_is_allowed(self):
        self.activate()
        proc = self.write('Write', {
            'file_path': 'docs/goodboy/behaviors/signup.feature',
            'content': FEATURE,
        })
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_adding_one_scenario_by_edit_is_allowed(self):
        self.activate()
        proc = self.write('Edit', {
            'file_path': 'docs/goodboy/behaviors/signup.feature',
            'old_string': 'x',
            'new_string': '  Scenario: Email taken\n    Given a visitor\n',
        })
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_every_part_of_a_multi_edit_is_checked(self):
        self.activate()
        proc = self.write('MultiEdit', {
            'file_path': 'docs/goodboy/behaviors/signup.feature',
            'edits': [
                {'old_string': 'a', 'new_string': 'Then they see "Hi"'},
                {'old_string': 'b', 'new_string': 'Then send_email() runs'},
            ],
        })
        self.assert_denied(proc)

    def test_goodboy_notes_with_code_are_denied(self):
        self.activate()
        proc = self.write('Write', {
            'file_path': os.path.join(self.root, 'docs/goodboy/notes.md'),
            'content': 'It should call `user.save()` when done.',
        })
        self.assert_denied(proc)

    def test_nothing_is_gated_when_off(self):
        proc = self.write('Write', {
            'file_path': 'docs/goodboy/behaviors/signup.feature',
            'content': 'import os',
        })
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_odd_content_does_not_crash(self):
        self.activate()
        proc = self.write('Write', {
            'file_path': 'docs/goodboy/behaviors/x.feature',
            'content': ['import os'],
        })
        self.assertEqual(proc.returncode, 2, proc.stderr)
        for raw in ('null', '[]', '{"tool_name": "Write", "tool_input": 5}'):
            proc = self.run_hook('enforce-behavioral.py', None, raw=raw)
            self.assertEqual(proc.returncode, 0, (raw, proc.stderr))


class TestQuestionGate(GateTestBase):

    def ask(self, label):
        return self.run_hook('enforce-behavioral.py', {
            'tool_name': 'AskUserQuestion',
            'tool_input': {'questions': [{
                'question': 'Which one do you want?',
                'options': [{'label': label, 'description': 'First choice'}],
            }]},
        })

    def test_question_with_code_is_denied(self):
        self.activate()
        self.assertEqual(self.ask('Use src/auth/session.ts').returncode, 2)

    def test_plain_question_is_allowed(self):
        self.activate()
        self.assertEqual(self.ask('Keep people signed in').returncode, 0)


class TestScreenCheck(GateTestBase):

    PLACEHOLDER = '(saying this part more simply below)\n'

    def show(self, delta, index=0, final=True, message_id='m1'):
        proc = self.run_hook('message-display.py', {
            'session_id': 's1', 'hook_event_name': 'MessageDisplay',
            'message_id': message_id, 'index': index, 'final': final,
            'delta': delta,
        })
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout) if proc.stdout.strip() else {}
        return out.get('displayContent')

    def test_off_means_text_shows_unchanged(self):
        self.assertIsNone(self.show('I changed `auth.py`.\n'))

    def test_plain_text_shows_unchanged(self):
        self.activate()
        self.assertIsNone(self.show('Visitors now see a welcome page.\n'))

    def test_line_with_code_is_hidden_and_the_rest_shows(self):
        self.activate()
        shown = self.show(
            'Visitors now see a welcome page.\n'
            'It only runs when the Next.js setup asks.\n'
            'Sign-up is faster.\n'
        )
        self.assertEqual(shown, (
            'Visitors now see a welcome page.\n'
            + self.PLACEHOLDER
            + 'Sign-up is faster.\n'
        ))

    def test_hidden_lines_in_a_row_leave_one_note(self):
        self.activate()
        first = self.show('See `auth.py`.\n', index=0, final=False)
        second = self.show('Then run `npm test`.\nAll good.\n', index=1)
        self.assertEqual(first, self.PLACEHOLDER)
        self.assertEqual(second, 'All good.\n')

    def test_program_block_is_hidden_across_batches(self):
        fence = '`' * 3
        self.activate()
        first = self.show(f'Here it is:\n{fence}python\nx = 1\n',
                          index=0, final=False)
        second = self.show(f'y = 2\n{fence}\nDone.\n', index=1)
        self.assertEqual(first, 'Here it is:\n' + self.PLACEHOLDER)
        self.assertEqual(second, 'Done.\n')

    def test_word_pictures_show_unchanged(self):
        fence = '`' * 3
        self.activate()
        picture = f'{fence}text\nSign up -> Welcome -> Home\n{fence}\n'
        self.assertIsNone(self.show(picture))

    def test_bad_input_shows_text_unchanged(self):
        self.activate()
        proc = self.run_hook('message-display.py', None, raw='not json')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), '')


class TestReplyCheck(GateTestBase):

    def test_off_means_no_check(self):
        self.assertEqual(self.stop('I changed `auth.py`.'), {})

    def test_plain_reply_passes(self):
        self.activate()
        self.assertEqual(
            self.stop('Visitors now land on a welcome page after signing up.'), {}
        )

    def test_reply_with_code_is_sent_back(self):
        self.activate()
        out = self.stop('I updated the `cancelSubscription()` function.')
        self.assertEqual(out['decision'], 'block')
        self.assertIn('plain', out['reason'].lower())

    def test_reply_correction_reads_calmly_to_the_user(self):
        self.activate()
        out = self.stop('I updated the `cancelSubscription()` function.')
        self.assertTrue(out['reason'].startswith('Saying that again more simply.'))
        self.assertNotIn('does not read code', out['reason'])

    def test_reply_check_cannot_loop_forever(self):
        self.activate()
        outcomes = [
            self.stop('See src/app/main.py', stop_hook_active=i > 0)
            for i in range(4)
        ]
        self.assertEqual(outcomes[0]['decision'], 'block')
        self.assertEqual(outcomes[-1], {})

    def test_bad_input_is_ignored(self):
        self.activate()
        for raw in ('', 'null', '[]', '{"last_assistant_message": 5}'):
            proc = self.run_hook('session-stop.py', None, raw=raw)
            self.assertEqual(proc.returncode, 0, (raw, proc.stderr))


class TestCheckBeforeDone(GateTestBase):

    def setUp(self):
        super().setUp()
        self.activate()
        self.add_feature()

    def test_broken_behavior_is_handed_back_once(self):
        self.save_status('failing')
        out = self.stop('I made a few changes to the signup page.')
        self.assertEqual(out['decision'], 'block')
        self.assertIn('New visitor signs up', out['reason'])
        self.assertEqual(
            self.stop('The signup page still has a problem I am looking at.'), {}
        )

    def test_cannot_claim_it_works_while_broken(self):
        self.save_status('failing')
        self.stop('I made a few changes.')
        out = self.stop('All done, signup is working!')
        self.assertEqual(out['decision'], 'block')

    def test_cannot_claim_it_works_when_not_checked(self):
        self.save_status('unverified')
        out = self.stop('Signup is working now.')
        self.assertEqual(out['decision'], 'block')
        self.assertIn('not checked', out['reason'].lower())

    def test_honest_unchecked_reply_passes(self):
        self.save_status('unverified')
        self.assertEqual(
            self.stop('I built the signup page. It has not been checked yet.'), {}
        )

    def test_can_claim_it_works_when_the_check_passed(self):
        self.save_status('passing')
        self.assertEqual(self.stop('Signup is working ✓'), {})

    def test_first_stop_runs_a_real_check(self):
        status = os.path.join(self.root, 'docs', 'goodboy', 'status.json')
        self.assertFalse(os.path.exists(status))
        out = self.stop('Signup is working now.')
        self.assertTrue(os.path.exists(status))
        self.assertEqual(out['decision'], 'block')

    def test_changes_after_a_check_make_it_stale(self):
        self.save_status('passing', checked_at=time.time() - 60)
        proc = self.run_hook('post-tool-use.py', {
            'tool_name': 'Edit',
            'tool_input': {'file_path': os.path.join(self.root, 'app.py')},
        })
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = self.stop('Signup is working now.')
        self.assertEqual(out['decision'], 'block')
        with open(os.path.join(self.root, 'docs', 'goodboy', 'status.json')) as f:
            self.assertEqual(json.load(f)['counts']['passing'], 0)


class TestRemindersReachTheModel(GateTestBase):

    def context(self, script, payload, event):
        proc = self.run_hook(script, payload)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)['hookSpecificOutput']
        self.assertEqual(out['hookEventName'], event)
        return out['additionalContext']

    def test_command_output_reminder(self):
        self.activate()
        text = self.context(
            'post-tool-use.py',
            {'tool_name': 'Bash', 'tool_input': {'command': 'ls'}},
            'PostToolUse',
        )
        self.assertIn('plain', text.lower())

    def test_saved_behavior_reminder_names_the_real_command(self):
        self.activate()
        text = self.context(
            'post-tool-use.py',
            {'tool_name': 'Write',
             'tool_input': {'file_path': 'docs/goodboy/behaviors/a.feature'}},
            'PostToolUse',
        )
        self.assertIn('/goodboy:dashboard', text)

    def test_helper_report_reminder(self):
        self.activate()
        text = self.context('subagent-stop.py', {}, 'SubagentStop')
        self.assertIn('plain', text.lower())

    def test_rules_survive_compaction(self):
        self.activate()
        self.add_feature()
        proc = self.run_hook('pre-compact.py', {})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('no code', proc.stdout.lower())
        self.assertIn('Signup', proc.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
