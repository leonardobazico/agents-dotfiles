import argparse


def add_directory_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--add-dir",
        action="append",
        default=[],
        help="directory to add to the workspace (repeatable)",
    )


def parse_arguments(arguments: list[str], description: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=description, allow_abbrev=False)
    add_directory_argument(parser)
    return parser.parse_args(arguments)


def append_directories(command: list[str], directories: list[str]) -> list[str]:
    for directory in directories:
        command.extend(["--add-dir", directory])
    return command
