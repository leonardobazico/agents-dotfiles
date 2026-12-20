from usage_test_support import read_fixture

SESSION_START = read_fixture("claude", "session_start")
SKILL_CALL = read_fixture("claude", "post_tool_use_skill")
SUBAGENT_SKILL_CALL = read_fixture("claude", "post_tool_use_skill_subagent")
SLASH_PROMPT = read_fixture("claude", "user_prompt_slash")
MID_SENTENCE_PROMPT = read_fixture("claude", "user_prompt_mid_sentence")
SKILL_READ = read_fixture("claude", "post_tool_use_read_skill")
FOREIGN_SKILL_READ = read_fixture("claude", "post_tool_use_read_foreign_skill")
PSTACK_SKILLS = ".claude/plugins/cache/cursor-plugins/pstack/0.15.51/skills"


def calling_skill(skill: str) -> dict:
    return {**SKILL_CALL, "tool_input": {"skill": skill}}


def prompting(prompt: str) -> dict:
    return {**SLASH_PROMPT, "prompt": prompt}


def reading(path) -> dict:
    return {**SKILL_READ, "tool_input": {"file_path": str(path)}}


def kind_name_invoked_by(line: str) -> list[str]:
    return line.split("\t")[4:]
