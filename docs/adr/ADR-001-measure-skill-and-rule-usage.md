# ADR-001: Measure skill and rule usage across coding agents and machines

## Status

Proposed

## Context

This repo distributes the same skills and `AGENTS.md` rules to four coding agents (Claude Code, Codex, OpenCode,
Antigravity) on four machines (labeled a, b, c, d). We need evidence to decide which skills and rules to adopt, keep, or
discard. Today the only signal is per agent and per machine: Claude Code keeps skill counters in `~/.claude.json`, and
each agent writes session transcripts in its own format. Nothing combines them, and nothing measures rules at all,
because a rule is never "invoked" the way a skill is.

Drivers and constraints:

- **Works across agents**, not only Claude Code.
- **Works across machines**: a skill unused on one machine may be used daily on another.
- **Private data stays private.** Session transcripts can hold project details. This repo is public; its beads store is
  private and syncs to a private remote through `make beads-push`.
- **Token budget.** The global `AGENTS.md` is at 3,491 of its 3,500-token cap, so any new always-loaded rule needs a
  trim first.
- **Enforcement Order** in the global `AGENTS.md`: prefer architecture, then deterministic scripts and checks, then
  prose, then human steps.

What the evidence says about measuring:

- **Usage counts are a weak signal.** Research evaluates a skill by its lift (paired runs with and without it), retires
  it only when the model scores well without it, and checks for conflicts between skills doing the same job. The
  Thoughtworks Technology Radar (Vol. 35) calls activity metrics such as tokens used poor proxies for value.
- **Rules are measured by compliance or corrections.** One study turns each instruction into a script that checks agent
  commits. pstack's `correct` skill pairs each rule with what enforces it, and drops a rule once its mistake cannot
  happen.
- **The Radar describes the target practice.** Its "feedback flywheel" (Trial, Nov 2026) asks at the end of each session
  whether a shared artifact should change, and recommends "continuously checking which artifacts are still used and up
  to date", removing as well as adding.
- **DORA** measures AI adoption with a self-reported survey and delivery outcomes. It has no measure for skills or
  rules.
- **No existing tool covers all four agents across machines.** AgentsView (Radar: Assess) parses sessions from all four
  and can merge machines through PostgreSQL, but whether it counts skill uses is unconfirmed. skillusage counts skills
  for Claude Code, Codex, and OpenCode, per machine only, and has no license.

## Options Considered

### Option 1: Feedback flywheel

At the end of a session the agent asks whether a skill or rule should change, and corrections the user gives are
recorded in the private beads store against the skill or rule they concern.

Pros:

- Works the same in every agent, because it is an instruction rather than a parser of each agent's files.
- Measures what research and the Radar say matters: misfires and corrections, not raw activity.
- Covers rules as well as skills.
- Matches a Radar technique at Trial.

Cons:

- Adds an always-loaded instruction to a global `AGENTS.md` that has 9 tokens of headroom.
- Depends on the agent asking and the user answering, so it misses skills that are silently never used.
- Gives no count of how often a skill fires.

### Option 2: AgentsView observability

Install AgentsView on each machine and merge sessions into a shared PostgreSQL database.

Pros:

- Existing tool, MIT licensed, local-first, on the Radar at Assess.
- Reads sessions from all four agents, including Antigravity.
- Built-in merge across machines.

Cons:

- Unconfirmed whether it counts skill uses; the Radar blurb names cost and cache metrics.
- A shared PostgreSQL database is new infrastructure holding transcript-derived data, outside the private beads store.
- Measures activity, which the evidence above treats as a weak signal on its own.
- Does not measure rules.

### Option 3: Own script into the private beads store

A tested script on each machine reads skill uses from each agent's local data and writes per-machine counts to the
private beads store, synced with `make beads-push`.

Pros:

- Fully under our control, and fits the existing beads sync and secret scanning.
- Deterministic and testable, which is level 2 of the Enforcement Order.
- Only counts leave the machine, not transcripts.

Cons:

- New code to maintain against four agents' changing file formats.
- Measures activity only, so it can flag unused skills but cannot justify keeping one.
- Does not measure rules.

## Recommendation

Option 1 (feedback flywheel) looks strongest as the primary signal, subject to team confirmation. It is the only option
that measures rules, it works in every agent without parsing their files, and it tracks corrections and misfires, which
the research and the Radar treat as the meaningful signal.

The options are not mutually exclusive: Option 1 records corrections, while Options 2 and 3 count usage. This ADR
decides only whether to adopt the flywheel. Its main gap, skills that are never used, is what Options 2 and 3 cover;
choosing between them is out of scope here and goes to a separate ADR, after a short check of whether AgentsView counts
skill uses.

### Consequences (if adopted)

- **Global `AGENTS.md`:** gains a short end-of-session instruction. Space must be freed first, for example by trimming
  the Testing philosophy section.
- **Private beads store:** becomes the record of corrections per skill and rule, so it grows with each session that
  produces one. Entries must follow the existing rule against writing secrets, paths, usernames, or hostnames.
- **Workflow:** discarding a skill or rule becomes a periodic review of recorded corrections, not a guess.
- **Follow-up decision:** a second ADR chooses the usage filter (Option 2 or 3) after a check of AgentsView on this
  machine, about 10 minutes, comparing its skill counts with the Claude Code counters.
- **Risk:** the instruction may be skipped by some agents or in short sessions, so the signal will be uneven across
  agents. Compliance with the instruction itself can be spot-checked in transcripts.

## Decision

_To be completed by the team after discussion. When filled in, update `Status` to `Accepted`._

## References

- Global `AGENTS.md`, section "Enforcement Order"
- [Thoughtworks Radar: Feedback flywheel](https://www.thoughtworks.com/radar/techniques/feedback-flywheel)
- [Thoughtworks Radar: AgentsView](https://www.thoughtworks.com/radar/tools/agentsview)
- [Thoughtworks Radar: Agent instruction bloat](https://www.thoughtworks.com/radar/techniques/agent-instruction-bloat)
- [Thoughtworks Radar Vol. 35](https://www.thoughtworks.com/content/dam/thoughtworks/documents/radar/2026/11/tr_technology_radar_vol_35_en.pdf)
- [ACES: Evaluating Skills, Not Just Agents](https://arxiv.org/pdf/2608.20614)
- [Beyond Gain: Measuring Skill Internalization](https://arxiv.org/pdf/2610.32322)
- [One Skill Too Many](https://arxiv.org/html/2610.11647v1)
- [Do They Do as They Are Told? (instruction compliance)](https://arxiv.org/pdf/2611.13709)
- [DORA 2025 State of AI-assisted Software Development](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf)
- [AgentsView](https://github.com/rgr4y/agentsview), [skillusage](https://github.com/ttmouse/skillusage)
- [pstack `correct` skill](https://github.com/cursor/plugins/blob/main/pstack/skills/correct/SKILL.md)
