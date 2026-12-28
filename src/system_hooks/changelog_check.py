"""Require a changelog entry when watched files change.

The hook compares the files staged for this commit with the branch's merge-base,
or a pre-commit `--from-ref`/`--to-ref` range. When a watched file changed, an
entry must be added or modified in the same comparison. So a branch needs one
entry, added in any of its commits.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from dataclasses import field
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

REPORT_ID = PROG
REPORT_TITLE = "Changelog"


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
    # Git prints `/` on every platform, and the patterns use `/` too.
    return {posixpath.normpath(line) for line in output.splitlines() if line.strip()}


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
    from_ref = os.environ.get("PRE_COMMIT_FROM_REF", "")
    to_ref = os.environ.get("PRE_COMMIT_TO_REF", "")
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
    target = os.environ.get("GITHUB_BASE_REF", "")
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
    return [f"{posixpath.normpath(posixpath.join(changes, unreleased))}/*.yaml"]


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
    parser.add_argument(
        "--report-dir",
        metavar="DIR",
        help=(
            "Write a report fragment for FlavioAmurrioCS/actions/sticky-comment to DIR. "
            "Default in GitHub Actions: $RUNNER_TEMP/pr-report."
        ),
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Don't write a report fragment, even in GitHub Actions.",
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


@dataclass
class Outcome:
    code: int
    globs: list[str] = field(default_factory=list[str])
    needing: list[str] = field(default_factory=list[str])
    entries: list[str] = field(default_factory=list[str])
    note: str | None = None
    error: str | None = None
    changie: bool = True

    def hints(self, *, markdown: bool = False) -> list[str]:
        def code(text: str) -> str:
            return f"`{text}`" if markdown else text

        hint = ", such as with `changie new`" if self.changie else ""
        globs = " or ".join(code(glob) for glob in self.globs)
        lines = [f"Add one matching {globs}{hint}."]
        if self.note is not None:
            lines.append(self.note)
        lines.append(f"To skip once: {code(f'SKIP={PROG} git commit ...')}")
        return lines


def check(args: argparse.Namespace) -> Outcome:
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
        entries = (
            sorted(path for path in compared.diff(entries_only=True) if matches(path, globs))
            if needing
            else []
        )
    except UsageError as e:
        return Outcome(EXIT_USAGE, error=str(e))
    code = EXIT_MISSING_ENTRY if needing and not entries else EXIT_OK
    return Outcome(
        code,
        globs=globs,
        needing=sorted(needing),
        entries=entries,
        note=compared.note,
        changie=not changelog,
    )


def head_sha() -> str | None:
    """The commit the report describes: a pull request's head, otherwise the workflow's commit."""
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    if event_path:
        try:
            with open(event_path, encoding="utf-8") as f:
                event: object = json.load(f)
        except (OSError, ValueError):
            event = None
        if isinstance(event, dict):
            pull_request = cast("dict[str, object]", event).get("pull_request")
            if isinstance(pull_request, dict):
                head = cast("dict[str, object]", pull_request).get("head")
                if isinstance(head, dict):
                    sha = cast("dict[str, object]", head).get("sha")
                    if isinstance(sha, str) and sha:
                        return sha
    return os.environ.get("GITHUB_SHA") or None


def run_url() -> str | None:
    server = os.environ.get("GITHUB_SERVER_URL", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    return f"{server}/{repo}/actions/runs/{run_id}" if server and repo and run_id else None


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def fragment(outcome: Outcome) -> dict[str, object]:
    """A version 1 fragment for FlavioAmurrioCS/actions/sticky-comment."""
    report: dict[str, object] = {"version": 1, "id": REPORT_ID, "title": REPORT_TITLE}
    if outcome.error is not None:
        report |= {
            "status": "neutral",
            "summary": "Couldn't check for a changelog entry",
            "details": f"`{PROG}`: {outcome.error}",
        }
    elif outcome.code == EXIT_MISSING_ENTRY:
        report |= {
            "status": "failure",
            "summary": (
                f"{plural(len(outcome.needing), 'changed file')} "
                f"{'needs' if len(outcome.needing) == 1 else 'need'} a changelog entry"
            ),
            "items": [{"name": path, "status": "failure"} for path in outcome.needing],
            "details": "\n\n".join(outcome.hints(markdown=True)),
        }
    elif outcome.needing:
        report |= {
            "status": "success",
            "summary": f"Changelog entry for {plural(len(outcome.needing), 'changed file')}",
            "items": [{"name": path, "status": "success"} for path in outcome.entries],
        }
    else:
        report |= {"status": "success", "summary": "No watched files changed"}
    sha = head_sha()
    if sha is not None:
        report["sha"] = sha
    url = run_url()
    if url is not None:
        report["runUrl"] = url
    return report


def report_dir(args: argparse.Namespace) -> str | None:
    """Where to write the fragment, or None to skip it."""
    if cast("bool", args.no_report):
        return None
    explicit = cast("str | None", args.report_dir) or ""
    if explicit:
        return explicit
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return None
    return os.path.join(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir(), "pr-report")


def write_report(directory: str, outcome: Outcome) -> None:
    """Write the fragment. A failure only warns: the check's result stands."""
    path = os.path.join(directory, f"{REPORT_ID}.json")
    try:
        os.makedirs(directory, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(fragment(outcome), f, indent=2)
            f.write("\n")
    except OSError as e:
        print(f"{PROG}: couldn't write the report to {path}: {e}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    outcome = check(args)
    directory = report_dir(args)
    if directory is not None:
        write_report(directory, outcome)

    if outcome.error is not None:
        print(f"{PROG}: {outcome.error}", file=sys.stderr)
    elif outcome.code == EXIT_MISSING_ENTRY:
        print(f"{PROG}: these changed files need a changelog entry:")
        for path in outcome.needing:
            print(f"  {path}")
        for line in outcome.hints():
            print(line)
    return outcome.code


if __name__ == "__main__":
    raise SystemExit(main())
