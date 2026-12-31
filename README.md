# system-hooks

[![Tests](https://github.com/FlavioAmurrioCS/system-hooks/actions/workflows/main.yaml/badge.svg?branch=main)](https://github.com/FlavioAmurrioCS/system-hooks/actions/workflows/main.yaml?query=branch%3Amain)
[![PyPI - Version](https://img.shields.io/pypi/v/system-hooks.svg)](https://pypi.org/project/system-hooks)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/system-hooks.svg)](https://pypi.org/project/system-hooks)

Popular [pre-commit](https://pre-commit.com) hooks, republished as
`language: system` hooks. Instead of pre-commit building an isolated environment
for each tool, these hooks run the tools you already have.

## Why

pre-commit installs its own copy of each tool, pinned by the hook's `rev`. That
copy easily drifts from the version in your `pyproject.toml` development
dependencies, your `mise.toml`, `uv tool` or your IDE, so pre-commit and your
editor disagree. These hooks use the same tool the rest of your setup uses.

The usual workaround is a `repo: local` hook, but then you copy the upstream
settings (`types`, `files`, `pass_filenames`, `require_serial` and so on) into
every project and keep them updated by hand. This repository keeps the upstream
definitions and only swaps how the tool runs.

Some upstream hooks also build the tool from source when installed, such as
the Go-based `vale`, `actionlint` and `dockerfmt`. mise installs prebuilt
binaries, which is much faster.

## Hook variants

Every hook comes in two variants:

- `<id>` runs the tool from your `PATH`. That covers an activated virtual
  environment or mise shell, and system installs. With
  `ruff` as a development dependency and the virtual environment active,
  `ruff-check` uses that `ruff`.
- `mise-<id>` runs the tool through [`mise exec`](https://mise.jdx.dev), for
  when mise isn't activated in your shell. It uses the version pinned in your
  project's `mise.toml`, falling back to your global mise configuration or the
  newest release, and installs it on demand.

Plain hooks need the tool on `PATH`, and `mise-` hooks need mise installed. A
few hooks call other programs too: `ty` runs `uv`, `vale-commit-msg` runs `sh`,
and the `oxfmt` hooks, `vp-check` and `renovate-config-validator` need `node`.

If a plain hook fails with `command not found`, the tool isn't on `PATH`. This
often happens when you commit from an IDE or git GUI without the virtual
environment active. Use the `mise-` variant instead.

## Usage

```yaml
repos:
  - repo: https://github.com/FlavioAmurrioCS/system-hooks
    rev: v2026.09.28 # Run `pre-commit autoupdate` to get the latest
    hooks:
      - id: ruff-check
      - id: ruff-format
      - id: mise-shellcheck
```

Each release gets a date tag in the form `vYYYY.MM.DD`, and
`pre-commit autoupdate` picks up new ones. A release pins the hook definitions,
not tool versions: those come from your environment or `mise.toml`.

## CI

These hooks don't work on [pre-commit.ci](https://pre-commit.ci): it runs hooks
without network access and installs nothing for `language: system` hooks. Skip
them there with `ci: skip: [...]`, or run pre-commit in GitHub Actions instead.
Install the tools first
with an action like [`jdx/mise-action`](https://github.com/jdx/mise-action).
The `mise-` variants only need mise.

## Available hooks

| Tool | Hook ids | Upstream |
| --- | --- | --- |
| `ruff` | `ruff-check`, `ruff-format` | [astral-sh/ruff-pre-commit](https://github.com/astral-sh/ruff-pre-commit) |
| `ty` | `ty` | [astral-sh/ty-pre-commit](https://github.com/astral-sh/ty-pre-commit) |
| `pyrefly` | `pyrefly-check` | [`facebook/pyrefly-pre-commit`](https://github.com/facebook/pyrefly-pre-commit) |
| `oxfmt` | `oxfmt`, `oxfmt-yaml`, `oxfmt-json` | [oxc-project/mirrors-oxfmt](https://github.com/oxc-project/mirrors-oxfmt) |
| `oxlint` | `oxlint` | [oxc-project/mirrors-oxlint](https://github.com/oxc-project/mirrors-oxlint) |
| `vp` | `vp-check` | local, for [voidzero-dev/vite-plus](https://github.com/voidzero-dev/vite-plus) |
| `actionlint` | `actionlint` | [rhysd/actionlint](https://github.com/rhysd/actionlint) |
| `arbitre` | `arbitre` | local, for [jdx/arbitre](https://github.com/jdx/arbitre) |
| `jactionlint` | `jactionlint` (deprecated, use `arbitre`) | [jdx/jactionlint](https://github.com/jdx/jactionlint) |
| `zizmor` | `zizmor` | [zizmorcore/zizmor-pre-commit](https://github.com/zizmorcore/zizmor-pre-commit) |
| `shfmt` | `shfmt` | [scop/pre-commit-shfmt](https://github.com/scop/pre-commit-shfmt) |
| `bash` | `bash-syntax-check` | local |
| `changie` | `changie-check` | local |
| `system-hooks` | `changelog-check` | this repository, see [below](#changelog-check) |
| `mise` | `mise-fmt`, `mise-lock` | local |
| `shellcheck` | `shellcheck` | [shellcheck-py/shellcheck-py](https://github.com/shellcheck-py/shellcheck-py) |
| `shuck` | `shuck` | [ewhauser/shuck](https://github.com/ewhauser/shuck) |
| `golangci-lint` | `golangci-lint-full`, `golangci-lint-fmt`, `golangci-lint-config-verify` | [golangci/golangci-lint](https://github.com/golangci/golangci-lint) |
| `dockerfmt` | `dockerfmt` | [reteps/dockerfmt](https://github.com/reteps/dockerfmt) |
| `hadolint` | `hadolint` | [hadolint/hadolint](https://github.com/hadolint/hadolint) |
| `rumdl` | `rumdl-fmt`, `rumdl-check` | [rvben/rumdl-pre-commit](https://github.com/rvben/rumdl-pre-commit) |
| `mado` | `mado` | [akiomik/mado](https://github.com/akiomik/mado) |
| `vale` | `vale`, `vale-commit-msg` | [vale-cli/vale](https://github.com/vale-cli/vale) |
| `tombi` | `tombi-format`, `tombi-lint` | [tombi-toml/tombi-pre-commit](https://github.com/tombi-toml/tombi-pre-commit) |
| `taplo` | `taplo-format`, `taplo-lint` | [ComPWA/taplo-pre-commit](https://github.com/ComPWA/taplo-pre-commit) |
| `ryl` | `ryl-check`, `ryl-check-markdown`, `ryl-format`, `ryl-format-markdown` | [owenlamont/ryl-pre-commit](https://github.com/owenlamont/ryl-pre-commit) |
| `jsonschema` | `sourcemeta-jsonschema-lint` | [sourcemeta/jsonschema](https://github.com/sourcemeta/jsonschema) |
| `pre-commit-hooks` | `trailing-whitespace`, `end-of-file-fixer`, `check-yaml`, `check-added-large-files`, `name-tests-test` | [pre-commit/pre-commit-hooks](https://github.com/pre-commit/pre-commit-hooks) |
| `check-jsonschema` | `check-jsonschema`, `check-metaschema` | [python-jsonschema/check-jsonschema](https://github.com/python-jsonschema/check-jsonschema) |
| `uv` | `pip-compile`, `uv-lock`, `uv-export`, `uv-sync`, `uv-audit` | [astral-sh/uv-pre-commit](https://github.com/astral-sh/uv-pre-commit) |
| `uv-to-pipfile` | `uv-to-pipfile` | [FlavioAmurrioCS/uv-to-pipfile](https://github.com/FlavioAmurrioCS/uv-to-pipfile) |
| `renovate` | `renovate-config-validator` | [renovatebot/pre-commit-hooks](https://github.com/renovatebot/pre-commit-hooks) |
| `gitleaks` | `gitleaks` | [gitleaks/gitleaks](https://github.com/gitleaks/gitleaks) |
| `betterleaks` | `betterleaks` | [betterleaks/betterleaks](https://github.com/betterleaks/betterleaks) |
| `trufflehog` | `trufflehog` | [trufflesecurity/trufflehog](https://github.com/trufflesecurity/trufflehog) |
| `ripsecrets` | `ripsecrets` | [sirwart/ripsecrets](https://github.com/sirwart/ripsecrets) |

Each id except `mise-fmt` and `mise-lock` also has a `mise-` variant. Those two
already run mise. See
[`.pre-commit-hooks.yaml`](.pre-commit-hooks.yaml) for the full definitions.

## Notes

- Override `args`, `files`, `types` and other options in your configuration as
  usual.
- A few hooks change upstream defaults, listed in the next section.
- `check-jsonschema` matches every JSON and YAML file and fails without a
  schema. Pass one, such as `args: [--schemafile, schema.json]` or
  `args: [--builtin-schema, vendor.github-workflows]`, and set `files:` to the
  files it applies to.
- `check-metaschema` and `sourcemeta-jsonschema-lint` also match every JSON and
  YAML file, and report the ones that aren't JSON Schemas as invalid. Set
  `files:` to your schema files.
- Some hooks overlap. `ruff-format` and `rumdl-fmt` both format
  Markdown, `ryl-format` and `oxfmt-yaml` both format YAML, `taplo` and
  `tombi` both format and lint TOML, `actionlint`, `arbitre` and `jactionlint`
  all lint GitHub Actions workflows, and `ty` and `pyrefly-check` both type
  check Python. `vp-check` runs the same checks as `oxfmt` and `oxlint`. Pick
  one per file type.
- `vp-check` runs `vp check --fix` on every file in the project, not only the
  staged files, and fails without a `package.json`. It type checks only when
  `lint.options.typeAware` and `lint.options.typeCheck` are set in
  `vite.config.ts`.
- `jactionlint` was renamed to `arbitre` in v3, which doesn't publish
  pre-commit hooks. The `jactionlint` hook stays at v2.7.2, the last version
  under that name. To switch, follow the
  [migration guide](https://arbitre.jdx.dev/v3-migration).
- `gitleaks`, `betterleaks`, `trufflehog` and `ripsecrets` all scan for
  secrets before a commit. `betterleaks` is a fork of `gitleaks`. Its v2 hook
  needs `bash`, and doesn't load configuration or ignore files automatically:
  set `BETTERLEAKS_CONFIG` and `BETTERLEAKS_IGNORE_FILE`. `trufflehog` only
  reports secrets it verified with the provider, so it needs network access.
  `ripsecrets` checks the staged files pre-commit passes it, while the others
  read the git history or diff.

## `changelog-check`

`changelog-check` fails when a commit or branch changes files you watch without
adding a changelog entry. This repository's own package provides it: install
it with `uv tool install system-hooks`, or use `mise-changelog-check`. List the
watched files in `args`. A directory ends with `/`, and globs work too:

```yaml
- id: changelog-check
  args: [src/, pyproject.toml]
```

- Without any watched files, every change needs an entry. Entry files never
  count as watched.
- `--files-from-cmd '<command>'` also watches the files the command prints, one
  per line, such as `docker-devtools build-context ls`. You can pass it more
  than once.
- `--filter-cmd '<command>'` gets the changed, watched files on stdin, one per
  line. Only the files it prints still need an entry. This repository uses
  [`scripts/yaml_data_changed.py`](scripts/yaml_data_changed.py) to ignore
  changes to YAML comments and formatting. You can pass it more than once.
- Commands run without a shell, from the repository root. They get the
  compared commits in `CHANGELOG_CHECK_FROM` and `CHANGELOG_CHECK_TO`, which is
  empty for the staged files.
- By default, an entry is a file matching
  `<changesDir>/<unreleasedDir>/*.yaml` from `.changie.yaml`. Without
  `changie`, pass globs: `args: [--changelog, CHANGELOG.md]`.
- A branch needs one entry. An entry added or modified earlier on the branch
  counts for its later commits. The hook compares the staged files with the
  branch's merge-base on the first of these that exists: `--base`, the pull
  request's target branch in GitHub Actions (`origin/$GITHUB_BASE_REF`),
  `origin/HEAD`, `origin/main` and `origin/master`. When none of them exists,
  it checks staged changes only. For a branch that targets a release branch,
  pass `--base origin/<release branch>` when you commit locally.
- In GitHub Actions, the hook also writes a "Changelog" section for
  [`FlavioAmurrioCS/actions/sticky-comment`](https://github.com/FlavioAmurrioCS/actions#sticky-comment)
  to `$RUNNER_TEMP/pr-report/changelog-check.json`. Use `--report-dir DIR` to
  write it elsewhere, also outside Actions, and `--no-report` to turn it off.
- To commit a change that doesn't need an entry, skip the hook once with
  `SKIP=changelog-check git commit`.
- Anyone can skip a local hook, so also run it in CI on pull requests, with the
  full history checked out:
  `pre-commit run changelog-check --from-ref origin/main --to-ref HEAD`.

## Changed defaults

These hooks don't use the upstream defaults. The `mise-` variants have the same
changes.

| Hook ids | Upstream | This repository | Effect |
| --- | --- | --- | --- |
| `ruff-check` | `args: []` | `args: [--fix, --unsafe-fixes]` | Applies all fixes on commit, including [unsafe ones](https://docs.astral.sh/ruff/linter/#fix-safety) that can change behavior. |
| `ty` | `entry: uv check ... --ty-version=<rev>` | no `--ty-version` | Uses the `ty` in your project environment instead of the hook release's version. Without one, `uv` picks the latest `ty` 0.0.x. |
| `shfmt` | `args: [--write]` | `args: [--indent=4, --case-indent, --space-redirects, --write]` | Formats with 4-space indents, indented `case` branches and a space after redirect operators. Because these flags are on the command line, `shfmt` ignores `.editorconfig`. |
| `ryl-check`, `ryl-check-markdown` | no `args` | `args: [--fix]` | Applies safe lint fixes to YAML in place. |
| `tombi-format`, `tombi-lint` | no `args` | `args: [--offline]` | Only uses schemas that `tombi` already cached. |
| `taplo-lint` | `args: [--default-schema-catalogs]` | `args: []` | Doesn't download schemas from the default schema catalogs. |
| `vale` | `types: [text]` | `types: [markdown]` | Only checks Markdown files. |

To get the upstream behavior back, set the upstream value in your
configuration. Your `args` or `types` replace these values instead of adding to
them:

```yaml
- id: ruff-check
  args: []
- id: shfmt
  args: [--write]
```

## Maintaining

`.pre-commit-config.yaml` in this repository is the source list, not the hook
setup for this repository. Each entry specifies an upstream repository and
version, the hooks to include, any overrides, and a custom `mise_tools` key
listing what `mise exec` should install. A local hook can also have a
`published` key: `main.py` publishes those values instead of this repository's
own, and `null` removes a key. `changelog-check` uses it to run this checkout's
code with this repository's `args`.

To regenerate `.pre-commit-hooks.yaml`, run:

```sh
./main.py
```

Don't edit `.pre-commit-hooks.yaml` by hand.

`.config/vale.ini` configures `vale`. Git ignores the styles it uses, and on a
fresh clone the `vale-sync` hook downloads them into `styles/` on the first
hook run. Add accepted words to
`styles/config/vocabularies/Project/accept.txt`.

To update every upstream `rev` to its latest tag, then regenerate
`.pre-commit-hooks.yaml` and run the hooks, run:

```sh
mise run bump
```

`bump` doesn't update tool versions in `.config/mise/config.toml` or the
`oxfmt` version in `additional_dependencies`. Update those by hand, and run
`mise lock` after changing a tool version. It adds a `Bump hook versions.`
changelog fragment. It skips `jactionlint`, which is frozen, and the
development releases of `pyrefly`.

Renovate updates a tool's version in `.config/mise/config.toml` and its hook's
`rev` in the same PR. On those PRs, `bump.yaml` runs `main.py` and pushes the
new `.pre-commit-hooks.yaml` with a changelog fragment.

### Workflows

`main.yaml` runs on every PR and push to `main`:

- `lint` runs this repository's hooks with the
  [`FlavioAmurrioCS/actions`](https://github.com/FlavioAmurrioCS/actions)
  `pre-commit` action. `jdx/mise-action` installs every tool in
  `.config/mise/config.toml` and exports its `SKIP`, so CI skips the same hooks
  as a local run.
- `manifest` runs `main.py` and fails when `.pre-commit-hooks.yaml` is out of
  date.
- `test` runs pytest on Python 3.11 to 3.15 on Linux, and on 3.15 on macOS and
  Windows.
- `package` builds the distributions and installs each one in a clean
  environment.
- `report` posts every job's results as one PR comment. It's the check `main`
  requires.

On a tag, `main.yaml` also publishes to PyPI.

### Changelog and releases

[`CHANGELOG.md`](CHANGELOG.md) is generated by [`changie`](https://changie.dev).
Don't edit it by hand.

- Add a fragment for every user-facing change with `changie new`. It's written
  to `.changes/unreleased/`. The kinds are Added, Changed, Deprecated, Removed,
  Fixed and Security. Changes that only touch CI or docs don't need one. The
  `changelog-check` hook enforces this for `src/`, and for
  `.pre-commit-hooks.yaml` when more than its comments change. A new upstream
  version often changes only those comments.
- When a fragment is merged to `main`, `prepare-release.yaml` opens or updates a
  `chore(release): vYYYY.MM.DD` PR, named after today's date in UTC. It rolls
  the fragments into `.changes/vYYYY.MM.DD.md` and `CHANGELOG.md`, and the PR
  description shows the release notes.
- Merging that PR makes `release.yaml` tag the merge commit and create the
  GitHub Release with the notes from `.changes/vYYYY.MM.DD.md`. It then runs
  `main.yaml` on the tag, which publishes to PyPI and attaches the signed
  distributions to the Release. If publishing fails, fix it and re-run
  `main.yaml` on the tag.
- After the release, `release.yaml` comments on each closed issue that a PR in
  the release closes, with a link to the release. Only PRs with a changelog
  entry count, so CI and docs changes don't comment.
- There's one release per day. If today's tag already exists, the fragments
  wait for the next day's scheduled run. To release sooner, pick a later date:
  `gh workflow run prepare-release.yaml -f version=vYYYY.MM.DD`.
- Locally, `mise run release [vYYYY.MM.DD]` does the same roll-up. It refuses a
  version whose tag already exists.
- A GitHub App opens the release PR when the `release-pr` environment has one,
  and its checks start by themselves. See the
  [setup](https://github.com/FlavioAmurrioCS/actions#use-your-own-github-app).
  Without an App, they wait until someone clicks **Approve workflows to run**.
