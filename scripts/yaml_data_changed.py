#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "ruamel-yaml>=0.19.1",
# ]
# ///
"""A `changelog-check --filter-cmd`: drop YAML files whose changes are only comments or formatting.

It reads paths on stdin and prints the ones that changed for real. A YAML file
counts when its data differs between `CHANGELOG_CHECK_FROM` and
`CHANGELOG_CHECK_TO`, or the staged file when that's empty. Other files pass
through.
"""

from __future__ import annotations

import os
import subprocess
import sys

from ruamel.yaml import YAML

YAML_SUFFIXES = (".yaml", ".yml")


def show(spec: str) -> str | None:
    """The file at `<commit>:<path>`, or `:<path>` for the staged one. None if it's missing."""
    result = subprocess.run(  # noqa: S603
        ("git", "show", spec),  # noqa: S607
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout if result.returncode == 0 else None


def data_changed(old: str | None, new: str | None) -> bool:
    if old is None or new is None:
        return old != new
    yaml = YAML(typ="safe")
    return bool(yaml.load(old) != yaml.load(new))


def main() -> None:
    from_ = os.environ["CHANGELOG_CHECK_FROM"]
    to = os.environ.get("CHANGELOG_CHECK_TO", "")
    for line in sys.stdin:
        path = line.strip()
        if not path:
            continue
        if not path.endswith(YAML_SUFFIXES) or data_changed(
            show(f"{from_}:{path}"), show(f"{to}:{path}")
        ):
            print(path)


if __name__ == "__main__":
    main()
