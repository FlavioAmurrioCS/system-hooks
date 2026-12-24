"""Tests for main.py, which generates .pre-commit-hooks.yaml from .pre-commit-config.yaml."""

from __future__ import annotations

import datetime as dt
import re
import subprocess
from pathlib import Path
from textwrap import dedent
from typing import cast

import pytest
from ruamel.yaml import YAML

import main

TOOL_REPO = "https://github.com/example/tool-pre-commit"
TOOL_MANIFEST = """\
- id: tool
  name: tool
  entry: tool check  # runs the checker
  language: python
  additional_dependencies: [tool-plugin]

  # Between two keys. main.py keeps this one, like upstream notes on args.
  types: [python]

  # About the next hook. main.py drops comment lines like these.
- id: tool-format
  name: tool format
  entry: tool format
  language: python
"""
DATE_LINE = re.compile(r"^# Updated: (\S+)$", re.MULTILINE)

Hooks = dict[str, dict[str, object]]


class FakeFetch:
    """Stands in for `fetch_remote_file`, so the tests don't use the network."""

    def __init__(self) -> None:
        self.manifests: dict[tuple[str, str], str] = {}
        self.calls: list[tuple[str, str]] = []

    def __call__(self, *, url: str, rev: str, path: str = ".pre-commit-hooks.yaml") -> str:
        assert path == ".pre-commit-hooks.yaml"
        self.calls.append((url, rev))
        return self.manifests[url, rev]


@pytest.fixture
def fetch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeFetch:
    monkeypatch.chdir(tmp_path)
    fake = FakeFetch()
    monkeypatch.setattr(main, "fetch_remote_file", fake)
    return fake


def generate(config: str) -> tuple[str, Hooks]:
    """Run main.py on `config`. Returns the manifest's text and its hooks by id."""
    Path(".pre-commit-config.yaml").write_text(dedent(config), encoding="utf-8")
    main.main()
    text = Path(main.OUTPUT_FILE).read_text(encoding="utf-8")
    hooks = cast("list[dict[str, object]]", YAML(typ="safe").load(text))
    return text, {cast("str", hook["id"]): hook for hook in hooks}


def updated(text: str) -> str:
    match = DATE_LINE.search(text)
    assert match is not None
    return str(match.group(1))


def set_updated(date: str) -> None:
    path = Path(main.OUTPUT_FILE)
    text = path.read_text(encoding="utf-8")
    path.write_text(DATE_LINE.sub(f"# Updated: {date}", text), encoding="utf-8")


def test_local_hook_runs_with_system(fetch: FakeFetch) -> None:
    _, hooks = generate("""\
        repos:
          - repo: local
            hooks:
              - id: lint
                name: lint
                entry: python lint.py
                language: python
                language_version: "3.12"
                additional_dependencies: [ruamel-yaml]
        """)
    assert hooks == {
        "lint": {"id": "lint", "name": "lint", "entry": "python lint.py", "language": "system"},
        "mise-lint": {
            "id": "mise-lint",
            "name": "lint",
            "entry": "mise exec --no-deps -- python lint.py",
            "language": "system",
        },
    }
    assert fetch.calls == []


def test_mise_tools_from_the_repo_or_the_hook(fetch: FakeFetch) -> None:
    del fetch
    _, hooks = generate("""\
        repos:
          - repo: local
            mise_tools: [node, "npm:some tool"]
            hooks:
              - id: from-repo
                name: from repo
                entry: check
                language: system
              - id: own
                name: own
                entry: check
                language: system
                mise_tools: [uv]
        """)
    assert hooks["mise-from-repo"]["entry"] == "mise exec node 'npm:some tool' -- check"
    assert hooks["mise-own"]["entry"] == "mise exec uv -- check"
    assert all("mise_tools" not in hook for hook in hooks.values())


def test_mise_prefixed_hook_gets_no_variant(fetch: FakeFetch) -> None:
    del fetch
    _, hooks = generate("""\
        repos:
          - repo: local
            hooks:
              - id: mise-fmt
                name: mise fmt
                entry: mise fmt
                language: system
        """)
    assert list(hooks) == ["mise-fmt"]
    assert hooks["mise-fmt"]["entry"] == "mise fmt"


def test_published_values_replace_and_null_removes(fetch: FakeFetch) -> None:
    del fetch
    _, hooks = generate("""\
        repos:
          - repo: local
            hooks:
              - id: changelog-check
                name: changelog-check
                entry: python src/changelog_check.py
                language: python
                always_run: true
                args: [src/]
                mise_tools: [pypi:system-hooks]
                published:
                  entry: changelog-check
                  language: python
                  args: null
                  always_run: null
        """)
    assert hooks["changelog-check"] == {
        "id": "changelog-check",
        "name": "changelog-check",
        "entry": "changelog-check",
        "language": "system",
    }
    assert (
        hooks["mise-changelog-check"]["entry"] == "mise exec pypi:system-hooks -- changelog-check"
    )


def test_upstream_hooks_merge_with_the_config(fetch: FakeFetch) -> None:
    fetch.manifests[TOOL_REPO, "v1.2.3"] = TOOL_MANIFEST
    text, hooks = generate(f"""\
        repos:
          - repo: {TOOL_REPO}
            rev: v1.2.3
            mise_tools: [tool]
            hooks:
              - id: tool
                language: system
                args: [--fix]
              - id: not-upstream
        """)
    assert fetch.calls == [(TOOL_REPO, "v1.2.3")]
    assert hooks == {
        "tool": {
            "id": "tool",
            "name": "tool",
            "entry": "tool check",
            "language": "system",
            "types": ["python"],
            "args": ["--fix"],
        },
        "mise-tool": {
            "id": "mise-tool",
            "name": "tool",
            "entry": "mise exec tool -- tool check",
            "language": "system",
            "types": ["python"],
            "args": ["--fix"],
        },
    }
    assert f"# region: {TOOL_REPO}\n" in text
    assert text.rstrip().endswith(f"# Sources\n#   {TOOL_REPO} v1.2.3\n{'#' * 80}")


def test_upstream_comments(fetch: FakeFetch) -> None:
    fetch.manifests[TOOL_REPO, "v1.2.3"] = TOOL_MANIFEST
    text, _ = generate(f"""\
        repos:
          - repo: {TOOL_REPO}
            rev: v1.2.3
            hooks:
              - id: tool
        """)
    assert "entry: tool check # runs the checker\n" in text
    assert "About the next hook" not in text
    assert "# Between two keys." in text


def test_upstream_mise_hook_gets_no_variant(fetch: FakeFetch) -> None:
    fetch.manifests[TOOL_REPO, "v1"] = (
        "- id: mise-tool\n  name: x\n  entry: x\n  language: python\n"
    )
    _, hooks = generate(f"""\
        repos:
          - repo: {TOOL_REPO}
            rev: v1
            hooks: [{{id: mise-tool}}]
        """)
    assert list(hooks) == ["mise-tool"]


def test_fetch_remote_file_reads_the_manifest_at_rev(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NO_CACHE", "1")  # don't read or write ~/.cache/persistent_cache

    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")

    def git(*args: str) -> None:
        subprocess.run(  # noqa: S603
            ("git", "-C", str(tmp_path), *identity, *args),  # noqa: S607
            check=True,
            capture_output=True,
        )

    git("init", "--quiet")
    manifest = tmp_path / ".pre-commit-hooks.yaml"
    manifest.write_text("- id: old\n", encoding="utf-8")
    git("add", "--all")
    git("commit", "--quiet", "--message", "old")
    git("tag", "v1")
    manifest.write_text("- id: new\n", encoding="utf-8")
    git("commit", "--quiet", "--all", "--message", "new")

    assert main.fetch_remote_file(url=tmp_path.as_uri(), rev="v1") == "- id: old\n"


def test_repositories_sorted_without_case(fetch: FakeFetch) -> None:
    for repo, hook in (("https://github.com/b/b", "b"), ("https://github.com/A/a.git", "a")):
        fetch.manifests[repo, "v1"] = f"- id: {hook}\n  name: x\n  entry: x\n  language: python\n"
    text, _ = generate("""\
        repos:
          - repo: https://github.com/b/b
            rev: v1
            hooks: [{id: b}]
          - repo: local
            hooks: [{id: l, name: l, entry: l, language: system}]
          - repo: https://github.com/A/a.git
            rev: v1
            hooks: [{id: a}]
        """)
    regions = re.findall(r"^# region: (.+)$", text, re.MULTILINE)
    assert regions == ["https://github.com/A/a", "https://github.com/b/b", "local"]


LOCAL_CONFIG = """\
    repos:
      - repo: local
        hooks:
          - id: fmt
            name: fmt
            entry: {entry}
            language: system
            minimum_pre_commit_version: "0"
    """


def test_new_manifest_gets_todays_date(fetch: FakeFetch) -> None:
    del fetch
    before = dt.datetime.now(dt.UTC).date().isoformat()
    text, _ = generate(LOCAL_CONFIG.format(entry="fmt"))
    after = dt.datetime.now(dt.UTC).date().isoformat()
    assert updated(text) in {before, after}


def test_date_kept_when_only_the_formatting_changed(fetch: FakeFetch) -> None:
    del fetch
    text, _ = generate(LOCAL_CONFIG.format(entry="fmt"))
    assert "minimum_pre_commit_version: '0'" in text
    # What the formatting hooks do to main.py's output: other quotes, more indentation.
    formatted = re.sub(r"^(?=- |  )", "  ", text.replace("'0'", '"0"'), flags=re.MULTILINE)
    Path(main.OUTPUT_FILE).write_text(formatted, encoding="utf-8")
    set_updated("2000-01-01")

    text, _ = generate(LOCAL_CONFIG.format(entry="fmt"))
    assert updated(text) == "2000-01-01"


def test_date_moves_when_a_hook_changes(fetch: FakeFetch) -> None:
    del fetch
    generate(LOCAL_CONFIG.format(entry="fmt"))
    set_updated("2000-01-01")

    text, _ = generate(LOCAL_CONFIG.format(entry="fmt --check"))
    assert updated(text) != "2000-01-01"
