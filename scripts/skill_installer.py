"""Copy skill folders into a skills directory, listing them in a ledger."""

import shutil
from pathlib import Path


class SkillInstallError(Exception):
    pass


def read_ledger(ledger: Path) -> set[str]:
    return set(ledger.read_text().split()) if ledger.exists() else set()


def is_occupied(path: Path) -> bool:
    return path.is_symlink() or path.exists()


def install_skill_folders(sources: list[Path], skills_dir: Path, ledger: Path) -> None:
    previous_skills = read_ledger(ledger)
    new_skills = sorted(source.name for source in sources)
    foreign = [
        name
        for name in new_skills
        if is_occupied(skills_dir / name) and name not in previous_skills
    ]
    if foreign:
        raise SkillInstallError(
            "refusing to overwrite skills this installer did not create: "
            + ", ".join(foreign)
        )
    for name in previous_skills:
        shutil.rmtree(skills_dir / name, ignore_errors=True)
    for source in sources:
        shutil.copytree(source, skills_dir / source.name)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("\n".join(new_skills) + "\n")
