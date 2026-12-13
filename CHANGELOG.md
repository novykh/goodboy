# Changelog

All notable changes to goodboy will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- The switch file is now called `.goodboy-on`; an existing `.behavior-first-mode` is renamed to it automatically and goodboy stays on
- In a git repository the switch file is listed in the repository's local exclude file, so it no longer shows up as an untracked change and is never shared

## [0.3.0] - 2026-12-12

### Added
- Screen check (Claude Code `MessageDisplay` hook): while a reply is drawn, lines with code are replaced on screen by "(saying this part more simply below)", and a program code block becomes one such note; the agent and the transcript keep the original text
- goodboy.xaiku.com website (`site/`)
- Reply check: every finished reply is inspected for code, file names, commands and raw error text; a slip is sent back to be said again in plain language (at most three times in a row)
- Question gate: questions put to the user are inspected the same way
- Behavior check (`skills/behavior-translator/check.py`): runs every agreed scenario and saves the real result to `docs/goodboy/status.json`; `--dashboard` rebuilds the overview page from it
- Check before done: after the project changes, the behavior check is re-run when the agent finishes; a broken behavior, or a claim that something works without a passing run, is handed back with the real result
- "Build and Check" and "Proof Before Praise" sections in the skills

### Changed
- The redo request after a slip opens with "Saying that again more simply." instead of "The user does not read code", since the user can see it
- Saying "goodboy" or "I don't know code", or typing `/goodboy:start`, now creates `.behavior-first-mode`, which is what switches the checks on
- The file gate now covers what the user reads (behavior files and notes under `docs/goodboy/`) and no longer blocks program files, which are the thing being built
- Every part of a multi-part edit is inspected; behavior words such as "when" or "should" no longer let code through
- Reminders now use the fields the agent actually reads, and the rules are restated on every user message and before compaction
- `/goodboy:status` and `/goodboy:dashboard` report the behavior check's output instead of the agent's own notes
- A scenario with missing, skipped or zero steps counts as not checked, never as passing
- Runner, dashboard and accumulator read `docs/goodboy/behaviors/` (was `docs/behaviors/`)

### Removed
- "Show me the code" no longer overrides behavior-first mode
- Markdown auto-translate nudge and the per-prompt technical-word detector (replaced by the checks above)

## [0.2.0] - 2026-03-17

### Added
- 7 hook types: PreToolUse, PostToolUse, UserPromptSubmit, SessionStart, Stop, SubagentStop, PreCompact
- Behavior-first mode gate on all hooks (only active when `.behavior-first-mode` exists)
- Markdown auto-translate: `.md` files with code are allowed but trigger behavioral translation
- Feature file quality gate: validates Gherkin structure before saving `.feature` files
- Bash output translator: reminds agent to translate technical output
- Behavioral question reframer: detects technical language in user prompts
- Session stop summary: reports saved behaviors at session end
- Subagent output translator: ensures subagent results are behavioral
- PreCompact context preserver: saves confirmed behaviors before compression
- Multi-platform support: Cursor, Codex, OpenCode, Gemini CLI
- Agents: behavioral-reviewer, feature-reviewer
- CLI visualization toolkit: flows, trees, tables, funnels, timelines, state diagrams
- 3-phase gated workflow with TaskCreate tracking (Map → Confirm → Save)
- 135 tests across 9 suites

### Changed
- Behavior-translator workflow: 11-step checklist → 3-phase gated workflow
- Feature files now save to `docs/goodboy/behaviors/`
- Dashboard now saves to `docs/goodboy/dashboard.html`
- Commands renamed: `start`, `dashboard`, `status`
- README rewritten to match v0.2 reality (no test execution claims)

### Removed
- Unused settings (goodboy.mode, goodboy.autoActivate, etc.)
- False test execution claims from README and docs

## [0.1.0] - 2026-03-14

### Added
- Core `behavior-translator` skill with HARD-GATE verification
- `being-a-goodboy` meta-skill for activation and session management
- PreToolUse hook enforcement (`enforce-behavioral.py`)
- SessionStart hook for auto-activation via `.behavior-first-mode` file
- Cross-platform hook wrapper (`run-hook.cmd`)
- Feature file accumulator (`accumulator.py`)
- Silent test runner with behavioral result translation (`test_runner.py`)
- HTML visualizer with Mermaid diagrams (`visualizer.py`)
- Shared utilities module (`utils.py`)
- Comprehensive test suite
- Full documentation: README, ARCHITECTURE, VISION, QUICKREF, COMPARISON, REFERENCES, INDEX
- Plugin marketplace configuration for distribution
- Slash commands: `/goodboy-status`, `/goodboy-activate`, `/goodboy-dashboard`
