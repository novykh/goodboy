# goodboy 🐕

**Talk to AI agents about behavior, not code.**

goodboy makes AI assistants accessible to non-technical users by enforcing behavioral verification. You describe what should happen, the agent maps it visually, and every confirmed behavior is saved as a spec.

---

## The Problem

You want to work with AI agents, but:
- They show you code you don't understand
- They talk in technical jargon (APIs, endpoints, functions)
- You can't tell if they actually understood what you meant
- There's no record of what you agreed the system should do

**Current AI agent frameworks assume you speak code.** Even as a developer, this gets exhausting. For non-technical stakeholders, it's completely unusable.

---

## The Solution

goodboy adds a mandatory verification layer: **the agent can only talk to you in behavioral terms.**

```
You: "When someone cancels their subscription, they should keep 
     access until the end of their billing period."

Agent: [Shows you a visual flow diagram]
       
       Customer clicks cancel 
         → confirmation prompt 
         → confirms 
         → subscription marked for end-of-period 
         → access continues 
         → billing period ends 
         → access removed 
         → confirmation email sent

       "I checked this against your system. Currently, access 
       is removed immediately on cancellation. This doesn't 
       match expected behavior. Want me to fix it?"
```

**What just happened (behind the scenes):**
1. Agent mapped your description to behavioral flows
2. Validated the map for gaps and contradictions
3. Saved the confirmed behavior as a `.feature` spec
4. Showed you the result visually (no code visible)

**You're writing specs without knowing it.** Every behavior you describe becomes a documented, shareable specification.

---

## Key Features

### 🚫 No Code Zone
Code is kept out of everything you read, and it is checked, not just requested. Every finished reply is inspected for code, file names, commands and raw error text; a reply that slips is sent back to the agent to be said again in plain language. The same check guards the questions it asks you and the behavior files it saves. Asking "show me the code" does not switch it off.

While a reply is drawn, lines with code are replaced on screen by "(saying this part more simply below)", so the slip doesn't stay in front of you; the plain redo follows.

Limits: the screen check works line by line, so the first attempt can still show with gaps before the redo. The agent and the conversation record keep the original text, and verbose view shows it. The checks look for code rather than every technical word. Claude Code's own screens (action approvals, tool lines) are outside goodboy's reach.

If the agent can't express something behaviorally, that's a signal the behavior itself isn't well-defined yet.

### ✅ Forced Behavioral Verification  
Before the agent can respond, it must:
1. Map its thinking to complete behavioral flows
2. Check for gaps, contradictions, circular paths
3. Fix the thinking if the map doesn't hold up
4. Only then present the behavioral map to you

**The behavioral map isn't presentation — it's the test of the agent's reasoning.**

**Handling Rambling & Off-Topic Requests:**
The agent is trained to synthesize sprawling or off-topic responses, discard UI and CSS styling requests (which shouldn't be handled by the behavioral layer), and extract purely actionable behavioral logic.

### 📝 Living Behavioral Specs
Every behavior you confirm gets saved to a `.feature` file. Over time you build a complete specification through conversation, without ever editing files directly.

### 🎨 Beautiful Visual Output
No more wall of text in a terminal. Behaviors are shown as:
- **Word-flow diagrams** (Mermaid flowcharts)
- **Expected vs Actual** comparison views  
- **Feature dashboards** showing what's passing/failing

Opens automatically in your browser. Dark mode included.

### 🔗 Two Tracks, One Codebase
- Stakeholders describe behaviors conversationally
- Developers still have full access to code-level tools
- **The `.feature` specs become the shared language between both sides**

---

## Quick Start

### Installation

**Note:** Installation differs by platform. Claude Code and Cursor have built-in plugin marketplaces. Codex, OpenCode, and Gemini CLI require manual setup.

#### Claude Code (Marketplace)

```bash
/plugin marketplace add novykh/goodboy
/plugin install goodboy@novykh
```

Or via CLI:

```bash
claude plugin marketplace add novykh/goodboy
claude plugin install goodboy@novykh
```

#### Cursor

In Cursor Agent chat:

```text
/add-plugin goodboy
```

Or search for "goodboy" in the plugin marketplace.

#### Codex

Tell Codex:

```
Fetch and follow instructions from https://raw.githubusercontent.com/novykh/goodboy/refs/heads/main/.codex/INSTALL.md
```

#### OpenCode

Tell OpenCode:

```
Fetch and follow instructions from https://raw.githubusercontent.com/novykh/goodboy/refs/heads/main/.opencode/INSTALL.md
```

#### Gemini CLI

```bash
gemini extensions install https://github.com/novykh/goodboy
```

To update:

```bash
gemini extensions update goodboy
```

### Activate

Say "Be a goodboy" or "I don't know code", or type `/goodboy:start`.

That creates a `.goodboy-on` file in the project root, which keeps goodboy and its automatic checks on for this and every later session. In a git repository goodboy lists the file in the repository's local exclude file (`.git/info/exclude`), so it never shows up as a change and is not shared with anyone else. To switch goodboy off, a developer deletes that file. An older `.behavior-first-mode` file is renamed to `.goodboy-on` automatically.

### Team Installation

Share goodboy with your whole team by installing with project scope (Claude Code):

```bash
claude plugin install goodboy@novykh --scope project
```

This writes to `.claude/settings.json`, which you commit to version control.

### Local Development

```bash
git clone https://github.com/novykh/goodboy.git
claude --plugin-dir ./goodboy
```

### Your First Behavioral Conversation

```bash
# Launch Claude Code
claude

# Activate goodboy
> You are a goodboy and I don't know code.

# Describe a behavior
> When a user tries to log in with the wrong password three 
  times, they should see a "forgot password?" link.

# The agent will:
# 1. Map the behavior visually
# 2. Ask clarifying questions if needed
# 3. Present the map for your confirmation
# 4. Save to .feature file
```

### Check Your Behavioral Specs

```bash
# View all behaviors
ls docs/goodboy/behaviors/

# Open the dashboard
open docs/goodboy/dashboard.html
```

### Update

```bash
/plugin update goodboy@novykh
```

### Troubleshooting

Plugin not loading? Run `/plugin validate goodboy` or `claude --debug`.
Agent still showing code? Say "I don't know code" or run `/reload-plugins`.

---

## How It Works

### The Flow

```
User describes behavior
    ↓
Agent creates behavioral map
    ↓
[GATE: Map valid?]
Does the map have gaps? Contradictions?
    ↓ YES → Fix thinking, retry
    ↓ NO  → Continue
    ↓
Show visual map to user
    ↓
[GATE: User confirms?]
User confirms or requests changes
    ↓ CHANGES → Revise map, re-present
    ↓ CONFIRMED → Continue
    ↓
Save to .feature file
    ↓
Done — behavior is documented
```

### The Architecture

**Three Layers:**
1. **Enforcement** — every reply, question and saved behavior file is inspected for code; slips are sent back
2. **Verification** — agreed behaviors are run for real (with Behave) after every change; "working", "not working" and "not checked yet" come only from that run
3. **Accumulation** — .feature files grow with every confirmed behavior

**Behind the Scenes:**
- Your conversations happen in behavioral language
- Every confirmed behavior is saved as a `.feature` spec
- The specs accumulate into a complete, shareable specification

---

## Use Cases

### For Product Managers
"I need to specify how the onboarding flow should work, but I don't want to write Jira tickets that get misinterpreted."

→ Describe the flow conversationally. The agent maps it, you confirm it, now engineering has a clear spec.

### For QA Leads
"I want comprehensive scenario coverage but I don't want to write specs manually."

→ Describe scenarios as you think of them. The agent accumulates them into `.feature` specs that the whole team can read.

### For Founders
"I know what I want my product to do, but I can't communicate it to developers without them asking 100 clarifying questions."

→ Talk to the agent. It will ask the clarifying questions and capture your answers as behavioral specs that engineering can work from.

### For Developers
"I'm tired of stakeholders asking to see the code, then getting confused, then saying 'that's not what I meant.'"

→ Show them the `.feature` file or the HTML visualizations. They can actually understand it. When they describe new behaviors, the agent writes the specs for you.

---

## Examples

### Example 1: Subscription Cancellation

**You say:**
> When customers cancel, they should keep access until their billing period ends.

**Agent shows:**
```
Customer clicks cancel 
  → confirmation: "Keep access until March 15?"
  → confirms
  → subscription marked for end-of-period
  → access continues (all features work)
  → March 15 arrives
  → access removed
  → email: "Your subscription has ended"

Edge: What if customer is in a free trial?
  → End access immediately
  → Show "Your trial has been cancelled"
```

**Agent saved this to `docs/goodboy/behaviors/subscription-cancellation.feature`.**

---

### Example 2: Password Reset Flow

**You say:**
> Show me the password reset behavior.

**Agent shows:**
```
User clicks "Forgot password"
  → enters email
  → valid email format?
    → no → "Please enter a valid email"
    → yes → "Check your email for reset link"
  → receives email within 2 minutes
  → clicks link (valid for 1 hour)
  → enters new password
  → "Password updated, you can now log in"

```

**Agent saved this to `docs/goodboy/behaviors/password-reset.feature`.**

---

### Example 3: Edge Case Discovery

**You say:**
> When users upload a profile photo, it should appear immediately.

**Agent:**
> Let me map that:
>
> User selects photo → uploads → processing → photo appears
>
> What should happen if:
> - The photo is too large (> 5MB)?
> - The photo isn't a valid image format?
> - The upload fails due to network issues?

**You clarify edge cases, agent adds them all to the behavioral spec.**

---

## Configuration

There is one mode: plain language only. It switches on when you say "goodboy" or "I don't know code", or type `/goodboy:start`, and stays on for that project. Asking to see code does not switch it off.

---

## Roadmap

### v0.3 (Current)
- [x] Agreed behaviors run for real (Behave or Cucumber) after every change
- [x] Reply, question and saved-file checks for code, with slips sent back
- [x] Screen check that keeps lines with code off the screen
- [x] goodboy.xaiku.com website

### v0.1
- [x] Behavioral mapping verification
- [x] PreToolUse hook enforcement
- [x] .feature file accumulation
- [x] Basic visual output
- [x] HTML dashboard with Mermaid diagrams
- [x] Plugin marketplace distribution
- [x] Slash commands (/goodboy:start, /goodboy:status, /goodboy:dashboard)
- [x] Multi-platform support (Claude Code, Cursor, Codex, OpenCode, Gemini CLI)
- [x] Markdown auto-translate (behavioral translation of docs with code; removed in v0.3)

### Next
- [ ] Multi-feature reconciliation
- [ ] Behavioral conflict detection
- [ ] Team collaboration (multiple stakeholders describing behaviors)
- [ ] Behavior evolution tracking (git history visualization)
- [ ] Natural language queries ("show all payment-related behaviors")

### v1.0
- [ ] Support for AutoGen, CrewAI, LangChain
- [ ] Behavioral regression alerts
- [ ] Public plugin marketplace release

---

## Philosophy

### Why "Behavior-First"?

Traditional development: code first, tests second, behavior is implicit.

BDD tried to fix this: behavior first, but you still need to learn Gherkin, write step definitions, run test frameworks.

**Behavior-First with AI:** behavior first, AI handles everything else, non-technical people participate fully.

### The No-Code Constraint is the Feature

The moment you show code, you've lost the non-technical person. This isn't about "dumbing things down" — it's about keeping everyone focused on **what the system should do**, not **how it does it**.

If the agent can't express something behaviorally, either:
1. The behavior isn't well-defined yet (ask clarifying questions)
2. The agent is thinking in implementation terms (make it rethink)

Either way, forcing behavioral language catches problems earlier.

### You're Writing Specs Without Knowing It

Every time you say "when X happens, the user should see Y" — that's a spec.

The agent:
- Understands what you mean
- Maps it to a complete behavioral flow
- Saves it as a `.feature` file
- Builds your specification over time

**You get full behavioral documentation without writing docs.** That's the dream.

---

## Contributing

We need:
- **Non-technical testers** — Can you actually use this? What's confusing?
- **BDD experts** — Are we generating good Gherkin? What are we missing?
- **Visual designers** — Make the HTML output even more beautiful

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

---

## Inspiration & References

- **[obra/superpowers](https://github.com/obra/superpowers)** — Skill-based agent framework that inspired our approach
- **Cucumber/SpecFlow/Behave** — The BDD tools we're building on (with respect)
- **Reflexion paper** — Agents verifying their own reasoning
- **Claude Code hooks** — The technical infrastructure that makes this possible

---

## License

MIT — use this however you want.

---

## FAQ

**Q: Do I need to know how to code to use this?**  
A: Nope. That's the entire point.

**Q: What if I want to see the code sometimes?**  
A: goodboy won't show it. Ask for a walkthrough or a picture instead and the agent will explain it in plain language.

**Q: Can I run the .feature files as tests?**
A: Yes, once Behave or Cucumber is set up in the project. After every change, and whenever you run `/goodboy:status`, each agreed behavior is run and reported as working, not working, or not checked yet. Without a runner, every behavior is reported as not checked yet.

**Q: What about complex technical behaviors like "optimize database queries"?**  
A: The agent will find the user-visible behavior: "search results should return in under 1 second" and work backwards. If there's no user-visible outcome, it's probably not a behavior — it's an implementation detail.

**Q: Won't this make the agent slower?**  
A: Yes, by 10-30%. Behavioral verification takes extra time. But reliability matters more than speed for specs.

**Q: Can multiple people describe behaviors for the same project?**  
A: Yes! The agent will detect contradictions and ask for clarification. The .feature file becomes the shared source of truth.

---

**Stop explaining your product in code. Start describing it in behavior.**

🐕 **goodboy** — because everyone deserves to understand what the system actually does.
