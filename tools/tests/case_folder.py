# Copyright 2026 Bold Minds
"""Helpers the tests of the tools and of write-skill share: write a case's files to its folder, and run main() there.

A file's contents are the case's text as it is, or any other value written as JSON, the way the scripts write it.
`<root>` stands for the case's folder, in a command and in what is printed.
"""

import contextlib
import io
import json
import shlex
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def each(groups: dict[str, dict[str, Any]]) -> list[tuple[str, str, dict[str, Any]]]:
    """List each case as its name, then the command line it runs (its group's key), then the case itself."""
    return [(name, command, case) for command, group in groups.items() for name, case in group.items()]


def text(held: Any) -> str:  # ruff: ignore[any-type]: whatever JSON a case contains
    """Return a file's contents: a text as it is, and anything else as JSON."""
    return held if isinstance(held, str) else json.dumps(held, indent=2, ensure_ascii=False) + "\n"


def put(root: Path, files: dict[str, Any]) -> None:
    """Write each file, creating its folders."""
    for name, held in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text(held).encode(errors="surrogateescape"))  # "\udcff" is the byte ff


def there(root: Path) -> dict[str, str]:
    """Read every file in the folder, including hidden ones."""
    files = [path for path in root.rglob("*") if path.is_file()]
    return {str(path.relative_to(root)): path.read_bytes().decode(errors="surrogateescape") for path in files}


def run(main: Callable[[list[str]], int], root: Path, command: str, within: str = ".") -> tuple[int, str]:
    """Run a script's main() on a command line, in the folder or one inside it; return the exit code and the output."""
    printed = io.StringIO()
    with contextlib.chdir(root / within), contextlib.redirect_stdout(printed):
        code = main(shlex.split(command.replace("<root>", str(root))))
    return code, printed.getvalue().replace(str(root), "<root>")
