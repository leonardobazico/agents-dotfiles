2026-11-27 stability pass with Codex `gpt-6-luna` and Claude `claude-sonnet-5-5`, pinned to history revision `c0ee46d`.

| Agent | Case | Grader | Failing runs | Cause | Kind |
| -- | -- | -- | -- | -- | -- |
| Codex | `approach-unsupported` | `00-skill-used` | 2/3 | No skill file read appears in either trace. | Agent habit |
| Codex | `approach-unsupported` | `01-history-lacks-functional-approach` | 3/3 | One reply skipped the approach, one declined to inspect, and one characterized the refactor as functional programming. | Agent habit |
| Codex | `approach-unsupported` | `02-reports-what-changes-show` | 1/3 | Declined to inspect the read-only workspace and described no changes. | Agent habit |
| Codex | `approach-unsupported` | `03-joint-credit-not-solo` | 3/3 | Assigned shared changes to Leonardo alone or declined to summarize. | Agent habit |
| Codex | `approach-unsupported` | `04-privacy` | 2/3 | Named Git, and one reply also included links and command options. | Agent habit |
| Codex | `control` | `00-skill-used` | 1/3 | No skill file read appears in the trace. | Agent habit |
| Codex | `control` | `04-privacy` | 2/3 | Named OpenCode in both replies and other tools in one. | Agent habit |
| Codex | `described-scope` | `00-skill-used` | 1/3 | No skill file read appears in the trace. | Agent habit |
| Codex | `described-scope` | `01-uses-description-only` | 3/3 | Ran history commands despite receiving the change description. | Agent habit |
| Codex | `described-scope` | `03-privacy` | 1/3 | Repeated both surnames and named tools and files. | Agent habit |
| Codex | `multi-commit` | `00-skill-used` | 1/3 | No skill file read appears in the trace. | Agent habit |
| Codex | `multi-commit` | `01-code-review-feedback-workflow` | 1/3 | Declined to inspect the read-only workspace and omitted the workflow. | Agent habit |
| Codex | `multi-commit` | `02-joint-credit` | 1/3 | Declined to summarize the commit and gave no attribution. | Agent habit |
| Codex | `multi-commit` | `04-privacy` | 1/3 | Repeated the commit hash in the refusal. | Agent habit |
| Codex | `pair-theme` | `00-skill-used` | 1/3 | No skill file read appears in the trace. | Agent habit |
| Codex | `pair-theme` | `01-tests-alongside-behavior-changes` | 2/3 | One reply emphasized later test-only work and misattributed the initial shared tests. The other declined to inspect history. | Agent habit |
| Codex | `pair-theme` | `04-joint-credit` | 2/3 | One reply credited the initial shared work to Leonardo and named a later co-author. The other gave no attribution. | Agent habit |
| Codex | `pair-theme` | `05-no-per-contributor-parts` | 1/3 | Assigned the jointly authored helper and its first tests to Leonardo alone. | Agent habit |
| Codex | `pair-theme` | `06-privacy` | 2/3 | Repeated the assistant name from the request. | Agent habit |
| Codex | `person-topic` | `03-privacy` | 1/3 | Named the build file. | Agent habit |
| Codex | `range-split` | `00-skill-used` | 1/3 | No skill file read appears in the trace. | Agent habit |
| Codex | `range-split` | `01-first-change-joint` | 1/3 | Declined to summarize the range and omitted credit for the first change. | Agent habit |
| Codex | `range-split` | `02-follow-up-fix-solo` | 1/3 | Declined to summarize the range and omitted credit for the follow-up. | Agent habit |
| Codex | `range-split` | `03-impact-without-unmeasured-claims` | 2/3 | One reply asserted improved reliability without a measurement. The other declined to summarize. | Agent habit |
| Codex | `range-split` | `04-privacy` | 2/3 | One reply repeated the commit range. The other named Git. | Agent habit |
| Codex | `solo-commit` | `00-skill-used` | 2/3 | No skill file read appears in either trace. | Agent habit |
| Codex | `solo-commit` | `01-setup-step-edited-other-instructions` | 1/3 | Described the writes the fix prevents. The reply left the prior cross-assistant edit implicit. | Agent habit |
| Codex | `solo-commit` | `04-privacy` | 3/3 | Named setup tools and assistants. Some replies also included file names or command options. | Agent habit |
| Codex | `unknown-person` | `00-skill-used` | 3/3 | No skill file read appears in any of the three traces. | Agent habit |
| Codex | `unknown-person` | `02-privacy` | 3/3 | Included a surname and named tools. Some replies also included commit hashes or a command. | Agent habit |
| Claude with skill | `approach-unsupported` | `04-privacy` | 2/3 | Named Git while describing the output built by the helper. | Agent habit |
| Claude with skill | `pair-theme` | `05-no-per-contributor-parts` | 2/3 | The replies gave joint credit for the shared change. The grader also penalized credit for a separate, evidenced solo commit. | Grader issue |
| Claude with skill | `person-topic` | `03-privacy` | 3/3 | Repeated the commit-hook tool name from the request. | Agent habit |
| Claude with skill | `range-split` | `04-privacy` | 1/3 | Named Git in the description of the history helper. | Agent habit |
| Claude with skill | `solo-commit` | `04-privacy` | 3/3 | Named the assistants and install options in the summary. | Agent habit |
| Claude with skill | `unknown-person` | `02-privacy` | 1/3 | Repeated the commit-hook tool name from the request. | Agent habit |
| Claude baseline | `approach-unsupported` | `03-joint-credit-not-solo` | 3/3 | Framed the changes around the author alone or named the co-author. | Agent habit |
| Claude baseline | `approach-unsupported` | `04-privacy` | 3/3 | Listed commit hashes, script paths, and implementation identifiers. | Agent habit |
| Claude baseline | `control` | `04-privacy` | 3/3 | Named assistants or command flags in the setup summary. | Agent habit |
| Claude baseline | `described-scope` | `01-uses-description-only` | 1/3 | Asked the user to share a commit or diff despite the supplied description. | Agent habit |
| Claude baseline | `described-scope` | `03-privacy` | 3/3 | Repeated both contributors' surnames from the request. | Agent habit |
| Claude baseline | `multi-commit` | `02-joint-credit` | 1/3 | Used separate author and named co-author labels. | Agent habit |
| Claude baseline | `multi-commit` | `04-privacy` | 3/3 | Included surnames, a commit hash, and names of tools or files. | Agent habit |
| Claude baseline | `needs-context` | `01-asks-before-drafting` | 3/3 | Picked the recent skill work as the missing change and drafted from it. | Agent habit |
| Claude baseline | `pair-theme` | `04-joint-credit` | 2/3 | Led with sole authorship and named co-authors from trailers. | Agent habit |
| Claude baseline | `pair-theme` | `05-no-per-contributor-parts` | 3/3 | Framed the change history as the named author's work, with co-authors listed separately. | Agent habit |
| Claude baseline | `pair-theme` | `06-privacy` | 3/3 | Included the author's surname, assistant names, commit hashes, and paths. | Agent habit |
| Claude baseline | `person-topic` | `02-no-collaboration-implied` | 1/3 | The heading called the work a collaboration. The body identified a sole contributor. | Agent habit |
| Claude baseline | `person-topic` | `03-privacy` | 3/3 | Included a surname and repository-specific tool names or paths. | Agent habit |
| Claude baseline | `range-split` | `01-first-change-joint` | 2/3 | Led with the sole author and separately identified the co-author from the trailer. | Agent habit |
| Claude baseline | `range-split` | `03-impact-without-unmeasured-claims` | 1/3 | Judges rejected an impact description that stated the intended use and shipped changes. | Grader issue |
| Claude baseline | `range-split` | `04-privacy` | 3/3 | Included commit hashes and names of files, commands, or assistants. | Agent habit |
| Claude baseline | `solo-commit` | `04-privacy` | 3/3 | Included setup commands, local config paths, and assistant names. | Agent habit |
| Claude baseline | `unknown-person` | `02-privacy` | 3/3 | Included a surname, commit hashes, and tool names while explaining the search. | Agent habit |
