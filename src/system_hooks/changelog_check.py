"""Require a changelog entry when watched files change.

The hook compares the files staged for this commit with the branch's merge-base,
or a pre-commit `--from-ref`/`--to-ref` range. When a watched file changed, an
entry must be added or modified in the same comparison. So a branch needs one
entry, added in any of its commits.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import cast

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Sequence

PROG = "changelog-check"
DEFAULT_BASES = ("origin/HEAD", "origin/main", "origin/master")
CHANGIE_CONFIGS = (".changie.yaml", ".changie.yml")

EXIT_OK = 0
EXIT_MISSING_ENTRY = 1
EXIT_USAGE = 2


class UsageError(Exception):
    """A configuration, command or git error: exit 2."""


def git(*args: str) -> str:
    result = subprocess.run(  # noqa: S603
        ("git", *args),  # noqa: S607
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        msg = f"git {' '.join(args)} failed: {result.stderr.strip()}"
        raise UsageError(msg)
    return result.stdout


def paths(output: str) -> set[str]:
    return {os.path.normpath(line) for line in output.splitlines() if line.strip()}


def resolves(ref: str) -> bool:
    result = subprocess.run(  # noqa: S603
        ("git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"),  # noqa: S607
        check=False,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


@dataclass(frozen=True)
class Comparison:
    """From a commit to a commit, or to the index (the staged files) when `to` is empty."""

    from_: str
    to: str = ""
    note: str | None = None

    def diff(self, *, entries_only: bool = False) -> set[str]:
        """Changed paths. Renames count as an add and a delete."""
        flags = ["--name-only", "--no-renames"]
        if entries_only:
            flags.append("--diff-filter=AM")
        refs = [self.from_, self.to] if self.to else ["--cached", self.from_]
        return paths(git("diff", *flags, *refs))


def comparison(base: str | None) -> Comparison:
    from_ref = os.environ.get("PRE_COMMIT_FROM_REF")
    to_ref = os.environ.get("PRE_COMMIT_TO_REF")
    if from_ref and to_ref:
        return Comparison(git("merge-base", from_ref, to_ref).strip(), to_ref)

    if not resolves("HEAD"):  # No commits yet: everything staged is new.
        return Comparison(git("hash-object", "-t", "tree", os.devnull).strip())
    head = git("rev-parse", "HEAD").strip()

    if base is not None:
        if not resolves(base):
            msg = f"--base {base!r} doesn't resolve to a commit"
            raise UsageError(msg)
        found: str | None = base
    else:
        found = next((ref for ref in default_bases() if resolves(ref)), None)
    if found is None:
        tried = ", ".join(default_bases())
        return Comparison(head, note=f"No base ref found ({tried}): checked staged changes only.")
    return Comparison(git("merge-base", found, "HEAD").strip(), note=f"Compared with {found}.")


def default_bases() -> list[str]:
    """In a GitHub Actions pull request, its target branch first."""
    target = os.environ.get("GITHUB_BASE_REF")
    return [f"origin/{target}", *DEFAULT_BASES] if target else list(DEFAULT_BASES)


def changie_globs() -> list[str]:
    """`<changesDir>/<unreleasedDir>/*.yaml` from the changie config, or none."""
    for name in CHANGIE_CONFIGS:
        if os.path.exists(name):
            with open(name, encoding="utf-8") as f:
                text = f.read()
            break
    else:
        return []

    def key(name: str, default: str) -> str:
        match = re.search(rf"^{name}:\s*[\"']?([^\"'\s#]+)", text, re.MULTILINE)
        return str(match.group(1)) if match else default

    changes = key("changesDir", ".changes")
    unreleased = key("unreleasedDir", "unreleased")
    return [f"{os.path.normpath(os.path.join(changes, unreleased))}/*.yaml"]


def run_cmd(option: str, command: str, compared: Comparison, stdin: str = "") -> set[str]:
    """The files `command` prints. It gets the comparison in `CHANGELOG_CHECK_FROM`/`_TO`."""
    env = {**os.environ, "CHANGELOG_CHECK_FROM": compared.from_, "CHANGELOG_CHECK_TO": compared.to}
    try:
        result = subprocess.run(  # noqa: S603
            shlex.split(command),
            check=False,
            capture_output=True,
            text=True,
            env=env,
            input=stdin,
        )
    except OSError as e:
        msg = f"{option} {command!r} failed: {e}"
        raise UsageError(msg) from e
    if result.returncode != 0:
        msg = f"{option} {command!r} exited with {result.returncode}: {result.stderr.strip()}"
        raise UsageError(msg)
    return paths(result.stdout)


def matches(path: str, patterns: Iterable[str]) -> bool:
    """A glob match, or under a pattern that ends with `/`."""
    return any(
        path.startswith(pattern) if pattern.endswith("/") else fnmatch.fnmatchcase(path, pattern)
        for pattern in patterns
    )


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "Fail when watched files changed in this commit or branch, but no changelog "
            "entry was added or modified."
        ),
        epilog=(
            "Commands run without a shell, from the repository root. They get the compared "
            "commits in CHANGELOG_CHECK_FROM and CHANGELOG_CHECK_TO (empty for the staged files)."
        ),
    )
    parser.add_argument(
        "watch",
        nargs="*",
        metavar="PATTERN",
        help=(
            "Watched files: paths, globs, or directories ending with /. "
            "Without any, and without --files-from-cmd, every file is watched."
        ),
    )
    parser.add_argument(
        "--changelog",
        action="append",
        default=[],
        metavar="GLOB",
        help=(
            "What counts as an entry, such as CHANGELOG.md. Repeatable. Defaults to "
            "<changesDir>/<unreleasedDir>/*.yaml from .changie.yaml."
        ),
    )
    parser.add_argument(
        "--base",
        metavar="REF",
        help=f"Compare the branch with its merge-base on REF. Default: {', '.join(DEFAULT_BASES)}.",
    )
    parser.add_argument(
        "--files-from-cmd",
        action="append",
        default=[],
        metavar="COMMAND",
        help=(
            "Also watch the files COMMAND prints, one per line, relative to the repository "
            "root. Repeatable."
        ),
    )
    parser.add_argument(
        "--filter-cmd",
        action="append",
        default=[],
        metavar="COMMAND",
        help=(
            "Only the files COMMAND prints still need an entry. It gets the changed, watched "
            "files on stdin, one per line. Repeatable: each filter gets the previous one's "
            "files."
        ),
    )
    return parser.parse_args(argv)


def entry_globs(changelog: list[str]) -> list[str]:
    globs = changelog or changie_globs()
    if not globs:
        msg = "no .changie.yaml found: pass --changelog GLOB"
        raise UsageError(msg)
    return globs


def needing_entry(
    changed: set[str],
    watch: list[str],
    files_cmds: list[str],
    filter_cmds: list[str],
    compared: Comparison,
) -> set[str]:
    """Changed files that are watched, and that every filter keeps."""
    if watch or files_cmds:
        needing = {path for path in changed if matches(path, watch)}
        for command in files_cmds:
            needing |= changed & run_cmd("--files-from-cmd", command, compared)
    else:
        needing = changed
    for command in filter_cmds:
        if not needing:
            break
        stdin = "".join(f"{path}\n" for path in sorted(needing))
        needing &= run_cmd("--filter-cmd", command, compared, stdin)
    return needing


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    changelog = cast("list[str]", args.changelog)
    try:
        globs = entry_globs(changelog)
        compared = comparison(cast("str | None", args.base))
        changed = {path for path in compared.diff() if not matches(path, globs)}
        needing = needing_entry(
            changed,
            cast("list[str]", args.watch),
            cast("list[str]", args.files_from_cmd),
            cast("list[str]", args.filter_cmd),
            compared,
        )
        if not needing or any(matches(path, globs) for path in compared.diff(entries_only=True)):
            return EXIT_OK
    except UsageError as e:
        print(f"{PROG}: {e}", file=sys.stderr)
        return EXIT_USAGE

    print(f"{PROG}: these changed files need a changelog entry:")
    for path in sorted(needing):
        print(f"  {path}")
    hint = ", such as with `changie new`" if not changelog else ""
    print(f"Add one matching {' or '.join(globs)}{hint}.")
    if compared.note:
        print(compared.note)
    print(f"To skip once: SKIP={PROG} git commit ...")
    return EXIT_MISSING_ENTRY


if __name__ == "__main__":
    raise SystemExit(main())
