from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from typing import TYPE_CHECKING
from typing import cast

import pytest

from system_hooks.changelog_check import EXIT_MISSING_ENTRY
from system_hooks.changelog_check import EXIT_OK
from system_hooks.changelog_check import EXIT_USAGE
from system_hooks.changelog_check import main

if TYPE_CHECKING:
    from pathlib import Path

FRAGMENT = ".changes/unreleased/Added-1.yaml"


def git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ("git", *args),  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def write(path: str, text: str = "x\n") -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def commit(*files: str, message: str = "change") -> None:
    for path in files:
        write(path, f"{path} {message}\n")
    git("add", "--all")
    git("commit", "--quiet", "--message", message)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository on `feature`, branched from an `origin/main` with one commit."""
    monkeypatch.chdir(tmp_path)
    for var in (
        "PRE_COMMIT_FROM_REF",
        "PRE_COMMIT_TO_REF",
        "GITHUB_ACTIONS",
        "GITHUB_BASE_REF",
        "GITHUB_EVENT_PATH",
        "GITHUB_REPOSITORY",
        "GITHUB_RUN_ID",
        "GITHUB_SERVER_URL",
        "GITHUB_SHA",
        "RUNNER_TEMP",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git("init", "--quiet", "--initial-branch=main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    write(".changie.yaml", "changesDir: .changes\nunreleasedDir: unreleased\n")
    commit(".changie.yaml", "src/app.py", "README.md", message="initial")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("switch", "--quiet", "--create", "feature")
    return tmp_path


def stage(*files: str) -> None:
    for path in files:
        write(path, f"{path} staged\n")
    git("add", "--all")


@pytest.mark.usefixtures("repo")
def test_staged_change_without_entry_fails(capsys: pytest.CaptureFixture[str]) -> None:
    stage("src/app.py")
    assert main(["src/app.py"]) == EXIT_MISSING_ENTRY
    out = capsys.readouterr().out
    assert "  src/app.py" in out
    assert ".changes/unreleased/*.yaml" in out


@pytest.mark.usefixtures("repo")
def test_staged_entry_passes() -> None:
    stage("src/app.py", FRAGMENT)
    assert main(["src/app.py", FRAGMENT]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_entry_earlier_on_branch_passes() -> None:
    commit(FRAGMENT, "src/app.py", message="first")
    stage("src/app.py")
    assert main(["src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_branch_change_without_entry_fails() -> None:
    commit("src/app.py", message="first")
    assert main(["src/app.py"]) == EXIT_MISSING_ENTRY


@pytest.mark.usefixtures("repo")
def test_all_files_without_changes_passes() -> None:
    assert main(["src/app.py", "README.md"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_unwatched_change_passes() -> None:
    stage("README.md")
    assert main(["src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_entry_files_are_not_watched() -> None:
    stage(FRAGMENT)
    assert main([FRAGMENT]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_deleted_entry_does_not_count() -> None:
    commit(FRAGMENT, message="add fragment")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("rm", "--quiet", FRAGMENT)
    stage("src/app.py")
    assert main(["src/app.py"]) == EXIT_MISSING_ENTRY


@pytest.mark.usefixtures("repo")
def test_on_base_branch_only_staged_counts() -> None:
    git("switch", "--quiet", "main")
    commit("src/app.py", message="on main")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    assert main(["src/app.py"]) == EXIT_OK
    stage("src/app.py")
    assert main(["src/app.py"]) == EXIT_MISSING_ENTRY


@pytest.mark.usefixtures("repo")
def test_range_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    commit("src/app.py", message="first")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "origin/main")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", "HEAD")
    assert main(["src/app.py"]) == EXIT_MISSING_ENTRY
    commit(FRAGMENT, message="entry")
    assert main(["src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_range_mode_ignores_staged(monkeypatch: pytest.MonkeyPatch) -> None:
    stage("src/app.py")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "origin/main")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", "HEAD")
    assert main(["src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_changie_config_dirs() -> None:
    write(".changie.yaml", "changesDir: 'notes'\nunreleasedDir: \"pending\" # comment\n")
    git("add", ".changie.yaml")
    stage("src/app.py", "notes/pending/Fixed-1.yaml")
    assert main(["src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_changie_defaults_when_keys_missing() -> None:
    write(".changie.yaml", "kinds: []\n")
    stage("src/app.py", FRAGMENT)
    assert main(["src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_changelog_override() -> None:
    stage("src/app.py", FRAGMENT)
    assert main(["--changelog", "CHANGELOG.md", "src/app.py"]) == EXIT_MISSING_ENTRY
    stage("CHANGELOG.md")
    assert main(["--changelog", "CHANGELOG.md", "src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_no_changie_config_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    os.remove(".changie.yaml")
    assert main(["src/app.py"]) == EXIT_USAGE
    assert "--changelog" in capsys.readouterr().err


@pytest.mark.usefixtures("repo")
def test_no_base_ref_checks_staged_only(capsys: pytest.CaptureFixture[str]) -> None:
    commit("src/app.py", message="first")
    git("update-ref", "-d", "refs/remotes/origin/main")
    assert main(["src/app.py"]) == EXIT_OK
    stage("src/app.py")
    assert main(["src/app.py"]) == EXIT_MISSING_ENTRY
    assert "No base ref found" in capsys.readouterr().out


@pytest.mark.usefixtures("repo")
def test_explicit_base() -> None:
    commit("src/app.py", message="first")
    git("branch", "upstream", "HEAD")
    assert main(["--base", "upstream", "src/app.py"]) == EXIT_OK
    assert main(["--base", "origin/main", "src/app.py"]) == EXIT_MISSING_ENTRY


@pytest.mark.usefixtures("repo")
def test_unknown_base_is_a_usage_error() -> None:
    assert main(["--base", "nope", "src/app.py"]) == EXIT_USAGE


@pytest.mark.usefixtures("repo")
def test_files_from_cmd() -> None:
    stage("src/app.py")
    assert main(["--files-from-cmd", "echo src/app.py"]) == EXIT_MISSING_ENTRY
    assert main(["--files-from-cmd", "echo README.md"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_failing_files_from_cmd_is_a_usage_error() -> None:
    assert main(["--files-from-cmd", "false", "src/app.py"]) == EXIT_USAGE
    assert main(["--files-from-cmd", "no-such-command-xyz", "src/app.py"]) == EXIT_USAGE


def test_new_repository_without_commits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    git("init", "--quiet")
    stage("src/app.py")
    assert main(["--changelog", "CHANGELOG.md", "src/app.py"]) == EXIT_MISSING_ENTRY
    stage("CHANGELOG.md")
    assert main(["--changelog", "CHANGELOG.md", "src/app.py"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_without_patterns_every_file_is_watched() -> None:
    stage("README.md")
    assert main([]) == EXIT_MISSING_ENTRY
    stage(FRAGMENT)
    assert main([]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_directory_and_glob_patterns() -> None:
    stage("src/pkg/mod.py")
    assert main(["src/"]) == EXIT_MISSING_ENTRY
    assert main(["src/*.py"]) == EXIT_MISSING_ENTRY
    assert main(["docs/", "*.md"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_staged_revert_of_branch_change_passes() -> None:
    original = open("src/app.py").read()  # noqa: SIM115
    commit("src/app.py", message="first")
    write("src/app.py", original)
    git("add", "src/app.py")
    assert main(["src/"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_files_from_cmd_gets_the_comparison(monkeypatch: pytest.MonkeyPatch) -> None:
    base = git("rev-parse", "origin/main")
    stage("src/app.py")
    expect_staged = f'test "$CHANGELOG_CHECK_FROM" = {base} && test -z "$CHANGELOG_CHECK_TO"'
    assert main(["--files-from-cmd", f"sh -c '{expect_staged} && echo src/app.py'"]) == (
        EXIT_MISSING_ENTRY
    )

    commit("src/app.py", message="first")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "origin/main")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", "HEAD")
    expect_range = f'test "$CHANGELOG_CHECK_FROM" = {base} && test "$CHANGELOG_CHECK_TO" = HEAD'
    assert main(["--files-from-cmd", f"sh -c '{expect_range} && echo src/app.py'"]) == (
        EXIT_MISSING_ENTRY
    )


FILTER = os.path.join(os.path.dirname(__file__), "..", "scripts", "yaml_data_changed.py")


@pytest.mark.usefixtures("repo")
def test_files_from_cmd_is_repeatable() -> None:
    stage("src/app.py", "README.md")
    args = ["--files-from-cmd", "echo nothing", "--files-from-cmd", "echo README.md"]
    assert main(args) == EXIT_MISSING_ENTRY


@pytest.mark.usefixtures("repo")
def test_filter_cmd_keeps_what_it_prints() -> None:
    stage("src/app.py", "README.md")
    keep_md = "grep '[.]md$'"
    assert main(["--filter-cmd", f"sh -c {shlex.quote(keep_md)}"]) == EXIT_MISSING_ENTRY
    drop_all = "cat > /dev/null"
    assert main(["--filter-cmd", f"sh -c {shlex.quote(drop_all)}"]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_filter_cmds_chain() -> None:
    stage("src/app.py", "README.md")
    keep_md = f"sh -c {shlex.quote('grep [.]md$')}"
    keep_py = f"sh -c {shlex.quote('grep [.]py$ || true')}"
    assert main(["--filter-cmd", keep_md, "--filter-cmd", keep_py]) == EXIT_OK


@pytest.mark.usefixtures("repo")
def test_filter_cmd_gets_only_changed_watched_files(tmp_path: Path) -> None:
    stage("src/app.py", "README.md")
    seen = tmp_path / "seen.txt"
    record = f"tee {shlex.quote(str(seen))}"
    assert main(["src/", "--filter-cmd", f"sh -c {shlex.quote(record)}"]) == EXIT_MISSING_ENTRY
    assert seen.read_text() == "src/app.py\n"


@pytest.mark.usefixtures("repo")
def test_failing_filter_cmd_is_a_usage_error() -> None:
    stage("src/app.py")
    assert main(["--filter-cmd", "false"]) == EXIT_USAGE


@pytest.mark.usefixtures("repo")
def test_yaml_filter_ignores_comment_only_changes() -> None:
    write("config.yaml", "key: value\n")
    git("add", "config.yaml")
    git("commit", "--quiet", "--message", "base")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    yaml_filter = f"{shlex.quote(sys.executable)} {shlex.quote(FILTER)}"

    write("config.yaml", "# a comment\nkey: 'value'\n")
    git("add", "config.yaml")
    assert main(["config.yaml", "--filter-cmd", yaml_filter]) == EXIT_OK

    write("config.yaml", "key: other\n")
    git("add", "config.yaml")
    assert main(["config.yaml", "--filter-cmd", yaml_filter]) == EXIT_MISSING_ENTRY


@pytest.mark.usefixtures("repo")
def test_pull_request_target_branch_is_the_default_base(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    commit("src/app.py", message="release fix")
    git("update-ref", "refs/remotes/origin/release", "HEAD")
    stage("README.md")

    # Against main, the release branch's change to src/app.py counts too.
    assert main(["src/"]) == EXIT_MISSING_ENTRY
    assert "Compared with origin/main." in capsys.readouterr().out

    monkeypatch.setenv("GITHUB_BASE_REF", "release")
    assert main(["src/"]) == EXIT_OK
    stage("src/app.py")
    assert main(["src/"]) == EXIT_MISSING_ENTRY
    assert "Compared with origin/release." in capsys.readouterr().out


def read_report(directory: Path) -> dict[str, object]:
    with open(directory / "changelog-check.json") as f:
        return cast("dict[str, object]", json.load(f))


@pytest.fixture
def actions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """GitHub Actions variables for a pull request run. Returns the report directory."""
    runner_temp = tmp_path / "runner-temp"
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"head": {"sha": "abc123"}}}))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_TEMP", str(runner_temp))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_SHA", "merge456")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    return runner_temp / "pr-report"


@pytest.mark.usefixtures("repo")
def test_no_report_outside_actions(tmp_path: Path) -> None:
    stage("src/app.py")
    assert main(["src/"]) == EXIT_MISSING_ENTRY
    assert not list(tmp_path.rglob("changelog-check.json"))


@pytest.mark.usefixtures("repo")
def test_report_for_missing_entry(actions: Path) -> None:
    stage("src/app.py", "README.md")
    assert main(["src/", "*.md"]) == EXIT_MISSING_ENTRY
    report = read_report(actions)
    assert report["version"] == 1
    assert report["id"] == "changelog-check"
    assert report["title"] == "Changelog"
    assert report["status"] == "failure"
    assert report["summary"] == "2 changed files need a changelog entry"
    assert report["items"] == [
        {"name": "README.md", "status": "failure"},
        {"name": "src/app.py", "status": "failure"},
    ]
    details = cast("str", report["details"])
    assert "Add one matching `.changes/unreleased/*.yaml`, such as with `changie new`." in details
    assert "Compared with origin/main." in details
    assert "`SKIP=changelog-check git commit ...`" in details
    assert report["sha"] == "abc123"
    assert report["runUrl"] == "https://github.com/owner/repo/actions/runs/42"


@pytest.mark.usefixtures("repo")
def test_report_summary_for_one_file(actions: Path) -> None:
    stage("src/app.py")
    assert main(["src/"]) == EXIT_MISSING_ENTRY
    assert read_report(actions)["summary"] == "1 changed file needs a changelog entry"


@pytest.mark.usefixtures("repo")
def test_report_for_entry_present(actions: Path) -> None:
    stage("src/app.py", FRAGMENT)
    assert main(["src/"]) == EXIT_OK
    report = read_report(actions)
    assert report["status"] == "success"
    assert report["summary"] == "Changelog entry for 1 changed file"
    assert report["items"] == [{"name": FRAGMENT, "status": "success"}]


@pytest.mark.usefixtures("repo")
def test_report_for_no_watched_changes(actions: Path) -> None:
    stage("README.md")
    assert main(["src/"]) == EXIT_OK
    report = read_report(actions)
    assert report["status"] == "success"
    assert report["summary"] == "No watched files changed"
    assert "items" not in report


@pytest.mark.usefixtures("repo")
def test_report_for_usage_error(actions: Path) -> None:
    assert main(["--base", "nope"]) == EXIT_USAGE
    report = read_report(actions)
    assert report["status"] == "neutral"
    assert "--base 'nope'" in cast("str", report["details"])


@pytest.mark.usefixtures("repo")
def test_report_sha_falls_back_to_github_sha(
    actions: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_EVENT_PATH")
    assert main([]) == EXIT_OK
    assert read_report(actions)["sha"] == "merge456"


@pytest.mark.usefixtures("repo")
def test_no_report_flag(actions: Path) -> None:
    assert main(["--no-report"]) == EXIT_OK
    assert not actions.exists()


@pytest.mark.usefixtures("repo")
def test_report_dir_outside_actions(tmp_path: Path) -> None:
    stage("src/app.py")
    directory = tmp_path / "reports"
    assert main(["--report-dir", str(directory), "src/"]) == EXIT_MISSING_ENTRY
    report = read_report(directory)
    assert report["status"] == "failure"
    assert "sha" not in report


@pytest.mark.usefixtures("repo")
def test_unwritable_report_dir_only_warns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("")
    assert main(["--report-dir", str(blocker / "sub")]) == EXIT_OK
    assert "couldn't write the report" in capsys.readouterr().err
