---
name: summarize-collaborative-changes
description: Use when asked to summarize how people collaborated on a code change for notes, retrospectives, or handoffs, including requests scoped to a commit, a change range, a topic, or related work to find.
---

# Summarize Collaborative Changes

Write a concise, evidence-based note that explains why a change was made, what the collaborators did together, and what
impact it had. Keep it understandable outside the source repository.

## Workflow

1. **Establish scope.** For a commit or range, run the bundled `scripts/inspect_git_history.py --scope <ref>` from the
   target repository. A commit prints its full patch; a range prints only messages and file stats, so inspect the
   commits that matter with `--scope <commit>`. For a topic or a request to find related work, run
   `scripts/inspect_git_history.py --search <term>...`, which lists commits whose messages contain every term. Use
   single words a commit message would likely contain; if nothing matches, retry with fewer or different words. Then
   inspect likely candidates with `--scope`. Resolve the script relative to this `SKILL.md`. If several candidates
   remain plausible, ask the user to choose. If there is no usable scope and no request to search, ask which change to
   cover before drafting.
2. **Gather evidence.** Inspect the relevant commit messages, author/co-author metadata, and the change itself. Use
   context supplied by the user to understand the motivation. Check tests or documentation when they clarify intent or
   impact.
3. **Separate facts from inference.** State the reason and impact only when supported by the user's context or the
   change evidence. If either is important but unclear, ask a focused question rather than inventing it. Call people
   collaborators only when evidence links at least two contributors to the same change. If only one contributor is
   evidenced, describe that person's contribution without implying collaboration. When multiple collaborators are
   evidenced but their individual roles are not, describe the shared contribution without dividing the work. Attribute
   distinct tasks only when the evidence supports them.
4. **Generalize for notes.** Explain the change in plain language. Keep only the technical detail needed to understand
   its reason and impact. Omit repository, project, ticket, file, class, endpoint, specific tool, product, assistant,
   and other implementation names; refer to them by their role instead.
5. **Protect identities.** Use human collaborators' first names only. For a bot or other non-person co-author without a
   first name, say “a co-author” or omit the name. Omit surnames, email addresses, usernames, account identifiers, and
   other personal details. Never include commit hashes.
6. **Draft the note.** Include the motivation and impact, not just a list of implementation steps. Keep it brief and
   avoid overstating outcomes, such as claiming a problem is fully fixed when the evidence only shows reduced
   variability.

## Output shape

Use a short heading that matches the evidence, such as **Collaboration summary** for multiple contributors or **Change
summary** for one, followed by 2–4 sentences or a few compact bullets. Cover:

- who contributed; describe shared work only when multiple collaborators are evidenced;
- why it was made;
- what changed for users, tests, or the development process as a result.

If the evidence establishes multiple collaborators but not individual roles, describe their shared work without dividing
it. If only one contributor is evidenced, do not describe the change as a collaboration.

## Final check

Before responding, confirm the note has a supported reason and impact, is understandable without repository context,
uses first names only, and contains no commit hashes, specific tool/product/assistant names, or other identifying
details.
