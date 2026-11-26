---
name: summarize-collaborative-changes
description: Use when asked what a person or people did on code changes, or how they did it with an approach such as TDD or functional programming, or to summarize a change and who made it for notes, retrospectives, or handoffs. Requests may give a commit, a change range, a short description of who did what, or a person, pair, topic, or theme to find in the history.
---

# Summarize Collaborative Changes

Write a concise, evidence-based note about the people behind a change: why it was made, who did it, and what changed.
Keep it understandable outside the source repository.

## Workflow

1. **Establish scope.** For history lookups, resolve the bundled script relative to this `SKILL.md` and run it from the
   target repository.

   | Request gives | Do |
   | -- | -- |
   | A commit or range | Run `scripts/inspect_git_history.py --scope <ref>`. A commit prints its full patch; a range prints only messages and file stats, so inspect the commits that matter with `--scope <commit>`. |
   | A topic or theme to find, with or without a named person | Run `scripts/inspect_git_history.py --search <term>...`, which lists commits whose messages contain every term. Use single words a commit message would likely contain; if nothing matches, retry with fewer or different words. Inspect likely candidates with `--scope`. |
   | A description of the change and who did it | The description is the evidence. Draft from it and credit the people it names. Run no Git commands, including `git log` or `git status`. Do not ask for a commit. |
   | Several plausible candidates | Ask the user to choose. |
   | Nothing usable, including a person alone without a topic, commit, range, or description | Ask one question naming what is missing. Do not pick a change yourself or draft. |

2. **Gather evidence.** Read the commit messages, author and `Co-authored-by` metadata, and the change itself. Use the
   user's context for motivation. Check tests or documentation when they clarify intent or impact.

3. **Attribute** by the rules below.

4. **Check reason and impact.** If the reason or impact has no support in the user's context or the change, ask one
   question; otherwise draft.

5. **Draft the note** in the output shape below.

## Attribution

| Evidence | Write |
| -- | -- |
| One contributor | That person's work. Never call it a collaboration or imply anyone else contributed, even when the request says "collaboration". |
| Several contributors on the same commits (author plus `Co-authored-by`) | Shared credit, undivided: each human by first name, an AI co-author as "a co-author". Never say which of them did any part. A co-author trailer counts even when the request names only one person. |
| Commits with different contributor sets | Credit each change to its own set: for example, the first change shared, the follow-up by one person alone. |
| A named person with no commits in the scope | Say "the history shows no contribution from <name>", naming the topic by its role, and do not summarize anyone else's work as theirs. |

## Evidence rules

- **Framing.** When asked about an approach or theme (such as TDD or functional programming), describe what the history
  shows and say plainly when it does not show that approach. Do not apply the approach's label to any part of the work,
  and do not call any part test-first or claim tests passed, unless a commit message states it.
- **Impact as change.** State impact as what changed. Do not add quality or outcome claims (more reliable, robust,
  confident, grounded, ensures) unless evidence measures them. Do not claim a problem is fully fixed when the evidence
  shows less.

## Privacy

Apply these rules whether or not the user asks, to the whole reply, including any lead-in or closing line. Names the
request uses count too.

| Evidence names | Write |
| -- | -- |
| A person | First name only. No surname, email, username, or account identifier. |
| An AI assistant | "a co-author", or omit it. |
| A commit hash, path, or link | Nothing; omit it. |
| A repository, project, ticket, file, function, command, tool, or product | Its role, for example "the build pipeline" for a pipeline tool's name, "the build file" for a file name. |
| A tool or topic name the request uses | Its role in every sentence, including one that restates the request: "the history shows no contribution from Sam to the build pipeline", not to "the Jenkins setup". |
| One thing acting on another's file or settings | Both roles and the owner: "one tool's setup edited another assistant's instructions", not "the setup edited shared instructions". |

## Output shape

A short heading (**Change summary** for one contributor, **Collaboration summary** for several), then 2-4 sentences or
at most 4 bullets covering who contributed, the problem or reason that prompted the change, and what changed for users,
tests, or the development process.

Before responding, check the whole reply:

1. Find proper nouns, identifiers, and file, command, tool, and product names. Keep only human first names. Replace each
   other one with its role ("the commit checks", "the build file").
2. Where one thing changed another's file or settings, confirm the reply says whose it was.
3. Confirm attribution and framing match the Attribution and Evidence rules sections.
