"""Install the skills a plugin's skills.txt lists into a skills directory.

Usage:
    install_skill_subset.py check <referencing tree> <plugin dir> <skills.txt>
    install_skill_subset.py install <plugin dir> <skills.txt> <skills dir>

`check` fails when a Markdown file in the referencing tree names a skill of the
plugin that skills.txt leaves out.
"""

import re
import sys
from pathlib import Path

from skill_installer import SkillInstallError, install_skill_folders


def read_subset(skills_txt: Path) -> list[str]:
    names = (line.strip() for line in skills_txt.read_text().splitlines())
    return [name for name in names if name and not name.startswith("#")]


def find_unlisted_references(
    referencing_tree: Path, plugin_skills: set[str], subset: set[str]
) -> list[tuple[str, Path]]:
    patterns = {
        name: re.compile(r"`/?" + re.escape(name) + r"`")
        for name in plugin_skills - subset
    }
    texts = {path: path.read_text() for path in referencing_tree.rglob("*.md")}
    return sorted(
        (name, path)
        for path, text in texts.items()
        for name, pattern in patterns.items()
        if pattern.search(text)
    )


def check_subset(referencing_tree: Path, plugin_dir: Path, skills_txt: Path) -> None:
    if not referencing_tree.is_dir():
        raise SkillInstallError(f"no referencing tree at {referencing_tree}")
    plugin_skills = {
        path.parent.name for path in (plugin_dir / "skills").glob("*/SKILL.md")
    }
    references = find_unlisted_references(
        referencing_tree, plugin_skills, set(read_subset(skills_txt))
    )
    if references:
        raise SkillInstallError(
            f"{skills_txt} leaves out {plugin_dir.name} skills the tree names:"
            + "".join(
                f"\n  {name} ({path.relative_to(referencing_tree)})"
                for name, path in references
            )
        )


def install_subset(plugin_dir: Path, skills_txt: Path, skills_dir: Path) -> None:
    sources = [plugin_dir / "skills" / name for name in read_subset(skills_txt)]
    missing = [source.name for source in sources if not source.is_dir()]
    if missing:
        raise SkillInstallError(
            f"{plugin_dir.name} has no skill named: " + ", ".join(missing)
        )
    ledger = skills_dir / f".{plugin_dir.name}-installed-skills.txt"
    install_skill_folders(sources, skills_dir, ledger)


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[0] == "check":
        check_subset(Path(argv[1]), Path(argv[2]), Path(argv[3]))
        return 0
    if len(argv) == 4 and argv[0] == "install":
        install_subset(Path(argv[1]), Path(argv[2]), Path(argv[3]))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SkillInstallError as error:
        print(f"install_skill_subset.py: {error}", file=sys.stderr)
        sys.exit(1)
