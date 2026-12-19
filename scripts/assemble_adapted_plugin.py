"""Assemble a Cursor plugin's Claude Code tree for another harness and its adapter.

Usage:
    assemble_adapted_plugin.py assemble <codex|agy|opencode> <tree> <adapter> <out>
    assemble_adapted_plugin.py install-opencode <assembled out> <opencode config>

`assemble` prints the path the harness installs from.
"""

import json
import shutil
import sys
from pathlib import Path

HARNESS_DISPLAY_NAMES = {
    "codex": "Codex",
    "agy": "Antigravity",
    "opencode": "OpenCode",
}
CLAUDE_ADAPTER_SENTENCE = (
    "In Claude Code, read [the Claude Code adapter]"
    "(../../docs/harness/claude-code.md) once per session before you follow this "
    "skill. It maps the Cursor names in pstack skills to Claude Code."
)
CLAUDE_ADAPTER_LINK = "](../../docs/harness/claude-code.md)"
# Antigravity hides a skill with this flag from slash commands as well as from the
# model, so the skill would be unreachable.
USER_ONLY_FLAG = "disable-model-invocation: true"
CODEX_MARKETPLACE_NAME = "agents-dotfiles-adapted"
OPENCODE_INSTALLED_LIST = "installed-skills.txt"
SHARED_FILES = ("README.md", "LICENSE")


class AssemblyError(Exception):
    pass


def adapter_sentence(harness: str) -> str:
    name = HARNESS_DISPLAY_NAMES[harness]
    return (
        f"In {name}, read [the {name} adapter](../../docs/harness/{harness}.md) "
        "once per session before you follow this skill. It maps the Cursor names "
        f"in pstack skills to {name}."
    )


def adapt_skill_text(text: str, harness: str) -> str:
    adapted = text.replace(CLAUDE_ADAPTER_SENTENCE, adapter_sentence(harness))
    adapted = adapted.replace(
        CLAUDE_ADAPTER_LINK, f"](../../docs/harness/{harness}.md)"
    )
    if harness == "opencode":
        # OpenCode skills sit in <config>/skills/, beside <config>/pstack/.
        adapted = adapted.replace("](../../", "](../../pstack/")
    if harness == "agy":
        adapted = adapted.replace(f"\n{USER_ONLY_FLAG}\n", "\n", 1)
    return adapted


def copy_skills(tree: Path, skills_out: Path, harness: str) -> None:
    shutil.copytree(tree / "skills", skills_out)
    adapted_count = 0
    for skill_file in skills_out.glob("*/SKILL.md"):
        text = skill_file.read_text()
        adapted_count += CLAUDE_ADAPTER_SENTENCE in text
        skill_file.write_text(adapt_skill_text(text, harness))
    if adapted_count == 0:
        raise AssemblyError(
            "no skill carries the upstream Claude Code adapter sentence; "
            "update CLAUDE_ADAPTER_SENTENCE"
        )


def copy_docs(tree: Path, docs_root: Path, harness: str, adapter: Path) -> None:
    shutil.copytree(
        tree / "docs",
        docs_root / "docs",
        ignore=shutil.ignore_patterns("claude-code.md"),
    )
    shutil.copyfile(adapter, docs_root / "docs" / "harness" / f"{harness}.md")
    for name in SHARED_FILES:
        if (tree / name).exists():
            shutil.copyfile(tree / name, docs_root / name)


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def write_codex_manifests(out: Path, plugin_root: Path, upstream: dict) -> None:
    write_json(
        plugin_root / ".codex-plugin" / "plugin.json",
        {**upstream, "skills": "./skills/"},
    )
    write_json(
        out / ".agents" / "plugins" / "marketplace.json",
        {
            "name": CODEX_MARKETPLACE_NAME,
            "plugins": [
                {
                    "name": upstream["name"],
                    "source": {
                        "source": "local",
                        "path": f"./{plugin_root.name}",
                    },
                    "policy": {
                        "installation": "AVAILABLE",
                        "authentication": "ON_INSTALL",
                    },
                    "category": "Productivity",
                }
            ],
        },
    )


def assemble(harness: str, tree: Path, adapter: Path, out: Path) -> Path:
    upstream = json.loads((tree / "plugin.json").read_text())
    manifest = {key: upstream[key] for key in ("name", "version", "description")}
    if out.exists():
        shutil.rmtree(out)
    plugin_root = out / manifest["name"]
    if harness == "opencode":
        copy_skills(tree, out / "skills", harness)
        copy_docs(tree, plugin_root, harness, adapter)
        return out
    copy_skills(tree, plugin_root / "skills", harness)
    copy_docs(tree, plugin_root, harness, adapter)
    if harness == "codex":
        write_codex_manifests(out, plugin_root, manifest)
        return out
    write_json(plugin_root / "plugin.json", manifest)
    return plugin_root


def read_installed_skills(config: Path, bundle_name: str) -> set[str]:
    listing = config / bundle_name / OPENCODE_INSTALLED_LIST
    return set(listing.read_text().split()) if listing.exists() else set()


def install_opencode(assembled: Path, config: Path) -> None:
    bundle = next(path for path in assembled.iterdir() if path.name != "skills")
    new_skills = sorted(
        path.name for path in (assembled / "skills").iterdir() if path.is_dir()
    )
    previous_skills = read_installed_skills(config, bundle.name)
    foreign = [
        name
        for name in new_skills
        if (config / "skills" / name).exists() and name not in previous_skills
    ]
    if foreign:
        raise AssemblyError(
            "refusing to overwrite skills this installer did not create: "
            + ", ".join(foreign)
        )
    for name in previous_skills:
        shutil.rmtree(config / "skills" / name, ignore_errors=True)
    shutil.rmtree(config / bundle.name, ignore_errors=True)
    for name in new_skills:
        shutil.copytree(assembled / "skills" / name, config / "skills" / name)
    shutil.copytree(bundle, config / bundle.name)
    (config / bundle.name / OPENCODE_INSTALLED_LIST).write_text(
        "\n".join(new_skills) + "\n"
    )


def main(argv: list[str]) -> int:
    if len(argv) == 5 and argv[0] == "assemble" and argv[1] in HARNESS_DISPLAY_NAMES:
        print(assemble(argv[1], Path(argv[2]), Path(argv[3]), Path(argv[4])))
        return 0
    if len(argv) == 3 and argv[0] == "install-opencode":
        install_opencode(Path(argv[1]), Path(argv[2]))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except AssemblyError as error:
        print(f"assemble_adapted_plugin.py: {error}", file=sys.stderr)
        sys.exit(1)
