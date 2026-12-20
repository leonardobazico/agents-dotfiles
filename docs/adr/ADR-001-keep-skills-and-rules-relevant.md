# ADR-001: Keep skills and rules relevant as coding agents evolve

## Status

Accepted (2026-12-19)

## Context

This repo distributes the same skills and `AGENTS.md` rules to four coding agents (Claude Code, Codex, OpenCode,
Antigravity) on four machines (labeled a, b, c, d). We need a strategy that keeps that set relevant over time: adding
what prevents real mistakes, and removing what no longer earns its place.

Two premises drive the decision:

1. **Models make mistakes by nature.** Coding agents run on probabilistic models with training biases, so a rule written
   in prose is followed most of the time, not every time. Research on instruction files confirms this: each instruction
   tends to be either followed consistently or never followed. The reliable way to remove a class of mistake is to make
   it impossible or detectable deterministically: architecture, types, lints, tests, fitness functions. pstack's
   `correct` skill applies this: fix each repeated mistake at the highest level that works, pair every remaining rule
   with what enforces it, and drop a rule once its mistake cannot happen. The global `AGENTS.md` already states the same
   order in its "Enforcement Order" section.
2. **The ecosystem changes almost daily.** New models, agent versions, and techniques can make a skill unnecessary (the
   model now does it unaided), harmful (it conflicts with a new built-in behavior or another skill), or newly needed.
   The Thoughtworks Technology Radar (Vol. 35) places the "feedback flywheel" at Trial and recommends "continuously
   checking which artifacts are still used and up to date", removing as well as adding. It also warns about "agent
   instruction bloat" and calls activity metrics such as tokens used poor proxies. Judging these changes stays a human
   decision, made on evidence.

Constraints:

- **Works across agents and machines**, not only Claude Code on one machine.
- **Private data stays private.** This repo is public; its beads store is private and syncs through `make beads-push`.
  Corrections made in work or client repos must not carry project details into either.
- **Token budget.** The global `AGENTS.md` is at 3,491 of its 3,500-token cap. Anything always loaded needs a trim
  first.
- **Beads stores are per repo.** `bd` finds the store of the repo it runs in, so recording a correction made in another
  repo into the agents-dotfiles store needs a deliberate cross-repo path.

Evidence sources available today:

- **Deterministic checks**: pre-commit hooks, `habit-hooks`, and test suites already run in this repo. Some rules can be
  checked by script in any repo's commits (for example, no em dashes and no `Co-Authored-By` trailers).
- **Skill evals with and without the skill**: `scripts/run_claude_evals.py` and `scripts/run_codex_evals.py`
  (`--without-skill`) can measure a skill's lift. Research also uses the unaided score to decide when a model has
  internalized a skill.
- **Usage counts**: per agent and per machine only. Claude Code keeps counters; the other agents need transcript
  parsing. Choosing a tool (AgentsView, skillusage, or our own script) is a separate decision.
- **User corrections**: frequent, but self-reported. Zero corrections cannot tell a working rule from one that never
  applied.

## Options Considered

### Option 1: Correction-driven prose (feedback flywheel)

When the user corrects the agent, record it, and periodically add or edit `AGENTS.md` rules and skills in response.

Pros:

- Works in every agent, because it is an instruction rather than a parser of each agent's files.
- Matches the Radar's flywheel technique at Trial.
- Covers rules as well as skills.

Cons:

- Answers a probabilistic failure with more prose, which is followed probabilistically. Rules accumulate into the bloat
  the Radar warns about.
- Zero corrections is ambiguous, so it cannot justify removing anything.
- Capture depends on the agent asking or the user reporting; aborted sessions and agents that skip the instruction leave
  gaps.
- Needs always-loaded tokens or a cross-repo write path, neither of which exists yet.

### Option 2: Enforcement-first lifecycle with evidence-based review

Every rule and skill moves through one lifecycle:

- **Fix at the highest level.** A repeated mistake is fixed with architecture or a deterministic check whose failure
  names the fix. Prose is written only for judgment calls.
- **Keep a rule table.** Each remaining rule is paired with what enforces it (a check, a test, an eval, or "prose
  only"). A correction about something an existing rule or skill already says is a repeat by definition, because the
  prose did not hold; the existing rule is the record, so no tracking is needed. A repeat on a "prose only" rule is
  moved up a level in the same change.
- **Review on evidence, on a schedule and on change.** A human reviews the set monthly and whenever a new model or agent
  version is adopted, using check results, eval lift and unaided scores, and usage counts as a filter for unused skills.
  Corrections are fixed in place when they happen (see Consequences).
- **Remove deliberately.** A rule is dropped once its mistake cannot happen; a skill is dropped when evals show no lift
  or the model does the task unaided.

Pros:

- Removes the model's variability where it matters, instead of relying on it to follow more prose.
- Gives removal a defensible basis (an enforced check, an eval result), which corrections alone cannot.
- Change-triggered review keeps pace with new models and agents, as the Radar recommends.
- Reuses what exists: pre-commit hooks, `habit-hooks`, eval runners, beads.

Cons:

- Higher upfront cost: writing checks and evals takes longer than writing a sentence.
- Some rules are judgment calls with no deterministic check; they stay "prose only" and rely on corrections.
- Requires review discipline from a human, on a cadence.
- Needs stable IDs for rules so a check, an eval, or a correction can point at one.

### Option 3: Observability-led

Install session observability (for example AgentsView, Radar: Assess) on each machine and drive keep or discard
decisions from usage and session metrics.

Pros:

- Existing tooling, little code to write.
- Sees silent non-use that corrections never reveal.

Cons:

- Measures activity, which the evidence treats as a weak signal on its own.
- Does not measure rules, and does not reduce mistakes by itself.
- Whether AgentsView counts skill uses is unconfirmed; a shared database adds infrastructure holding transcript-derived
  data.

### Option 4: Status quo, manual review

Keep editing rules and skills ad hoc when something feels off, as today.

Pros:

- No new work or tooling.

Cons:

- No evidence behind adding or removing; the global `AGENTS.md` is already at its token cap.
- Changes in models and agents go unnoticed until something breaks.

## Recommendation

Option 2 (enforcement-first lifecycle with evidence-based review) looks strongest, subject to team confirmation. It is
the only option that addresses both premises: it removes model variability through deterministic enforcement, and it
keeps the set current through human review on evidence when models and agents change. Options 1 and 3 become inputs to
it rather than strategies of their own: corrections are fixed in place as they happen, and usage counts are a filter for
what to review. The choice of usage-counting tool stays a separate ADR.

### Consequences (if adopted)

- **Rule table and IDs:** each rule gets a short ID and an entry naming its enforcer. The table must live outside the
  always-loaded global `AGENTS.md`, because of the token cap.
- **Correction handling, fix in place first:** a correction is fixed in the same change at the highest level that works,
  as pstack's `correct` skill does, and nothing is recorded for later. Review evidence comes from check results, evals,
  and usage counts, so no cross-repo write path is needed and no project details leave the repo.
- **Minimal recording as a fallback:** if a review finds that fixing in place leaves too little evidence (for example,
  the same rule keeps needing fixes in different sessions or machines, and no one connects them), add recording that
  holds only the rule or skill ID, the agent, the machine label, and the date, with no free text, written through one
  wrapper script into the agents-dotfiles beads store with `bd create`. The human makes that call during a review.
- **New checks:** rules that can be checked by script (commit content, formatting, file layout) gain checks in
  pre-commit hooks or a shared script usable from any repo.
- **Evals as the removal gate:** a skill is removed only after a with and without eval, or an unaided-score check, on
  the current models.
- **Review cadence:** a monthly recurring beads issue schedules the review, plus a review whenever a new model or agent
  version is adopted. Each review records what was added, enforced, or removed. When reviews start, and which evidence
  the first ones use before a usage-counting tool exists, is set by the implementation phase if this option is approved.
- **pstack first:** pstack is installed on every agent and machine before the usage-counting work starts, so fixing in
  place runs through its `correct` skill everywhere and the usage counts cover it from the start.
- **Follow-up decisions:** the usage-counting tool (AgentsView, skillusage, or our own script) goes to a separate ADR,
  after a check covering all four agents.
- **Risk:** checks and evals cost maintenance as agent formats change, and judgment-call rules will remain prose. The
  review itself depends on human discipline, which the recurring issue mitigates but does not guarantee.

## Decision

Adopt Option 2, the enforcement-first lifecycle with evidence-based review, with the consequences listed under the
recommendation. The implementation phase sets when reviews start and which evidence the first ones use. The
usage-counting tool stays a separate ADR.

Implementation note (2026-12-20): the implementation phase settled the usage-counting tool without a separate ADR. Usage
is counted by this repo's own agent hooks and logging script, with per-machine summaries reviewed by the human before
they reach the private beads store. AgentsView and skillusage were not adopted.

## References

- Global `AGENTS.md`, section "Enforcement Order"
- [pstack `correct` skill](https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md)
- [Thoughtworks Radar: Feedback flywheel](https://www.thoughtworks.com/radar/techniques/feedback-flywheel)
- [Thoughtworks Radar: Agent instruction bloat](https://www.thoughtworks.com/radar/techniques/agent-instruction-bloat)
- [Thoughtworks Radar: AgentsView](https://www.thoughtworks.com/radar/tools/agentsview)
- [Thoughtworks Radar Vol. 35](https://www.thoughtworks.com/content/dam/thoughtworks/documents/radar/2026/11/tr_technology_radar_vol_35_en.pdf)
- [Do They Do as They Are Told? (instruction compliance)](https://arxiv.org/pdf/2611.13709)
- [ACES: Evaluating Skills, Not Just Agents](https://arxiv.org/pdf/2608.20614)
- [Beyond Gain: Measuring Skill Internalization](https://arxiv.org/pdf/2610.32322)
- [One Skill Too Many](https://arxiv.org/html/2610.11647v1)
- Peer reviews of the previous draft by Codex, Antigravity, Claude Sonnet, and Claude Fable (2026-12-18 and 2026-12-19)
