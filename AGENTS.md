# Agent instructions

Instructions for AI coding agents working in this repository.

## About

`system-hooks` republishes popular pre-commit hooks as `language: system`
hooks, so they run the tools a project already has instead of building their
own copies. Its Python package, published to PyPI, holds the
`changelog-check` hook. The version comes from Git tags as a date.

The shared setup comes from the `base` type of the
[copier-python](https://github.com/FlavioAmurrioCS/copier-python) template, not
from the types for Python packages. Also, `.pre-commit-config.yaml` is the
source of the published hooks, not just this repository's lint setup.

## Layout

- `.pre-commit-config.yaml`: the source list of the published hooks, and also
  the hooks this repository runs on itself. Each upstream entry gives a
  repository, its `rev` and the hooks to include, with any overrides.
- `main.py`: a `uv` script that generates `.pre-commit-hooks.yaml` from
  `.pre-commit-config.yaml`. It fetches each upstream manifest at its `rev`
  with `git fetch`, so it needs network access. Never edit
  `.pre-commit-hooks.yaml` by hand.
- `src/system_hooks/`: the package. `changelog_check.py` is the
  `changelog-check` hook and console script.
- `scripts/yaml_data_changed.py`: a `changelog-check` filter that ignores
  YAML changes to comments or formatting.
- `tests/`: pytest tests, named `*_test.py`. `main_test.py` runs `main.py` on
  small configs with a fake fetch, without network access.
- `.config/`: tool configuration. `mise/config.toml` pins every tool and
  defines the tasks. Its `SKIP` lists the hooks that can't run here.
  `mise/mise.lock` locks the tools. The `mado`, `ryl`, `tombi` and `vale`
  configs are in `.config/` as well.
- `.changes/`: `changie` entries. `unreleased/` holds the pending ones.
- `styles/`: vale packages from `vale sync`, ignored by Git. Only the project
  vocabulary under `styles/config/vocabularies/Project/` is tracked.
- `.github/workflows/`: `main.yaml` runs lint, the manifest check, tests and a
  package check, and publishes to PyPI on a tag. `bump.yaml` regenerates the
  manifest on Renovate PRs, and `mise-lock.yaml` reruns `mise lock` on them.
  `prepare-release.yaml` opens the release PR, and
  `release.yaml` tags the release and starts `main.yaml` on the tag.

## Commands

```sh
mise install          # tools from .config/mise/config.toml
mise run setup        # vale styles and git hooks, once per clone
mise run lint         # every pre-commit hook on every file
mise run test         # pytest with coverage
./main.py             # regenerate .pre-commit-hooks.yaml
mise run bump         # update every upstream rev, then regenerate
changie new           # add a changelog entry
```

`SKIP` comes from `[env]` in the mise config, so run `git commit` and
`pre-commit run` with mise active. The `pre-commit` and `commit-msg` hooks run
on every commit. Never skip them with `--no-verify`.

`main.py`'s output isn't formatted. After `./main.py`, run `mise run lint`, or
the hooks on `.pre-commit-hooks.yaml`, before reading its diff.

## Adding a hook

1. Add the upstream repository to `.pre-commit-config.yaml` with its `rev` and
   the hook ids to publish. Give each hook `language: system`, and an empty
   `additional_dependencies` where upstream sets some, so this repository's
   own run doesn't build an environment.
1. Set `mise_tools` on the repository, or on a hook, to the tools
   `mise exec` should install for the `mise-` variant. Without it, the variant
   runs `mise exec --no-deps`.
1. Add the tool to `.config/mise/config.toml` at the version that matches the
   `rev`, and run `mise lock`.
1. Add a rule to `.github/renovate.json` that groups the tool's mise
   dependency with the hook repository, like the existing ones.
1. Run `./main.py`, then `mise run lint`. Add the hook to the README's
   "Available hooks" table, and add an Added entry with `changie new`.

A hook without an upstream manifest goes under `repo: local` with its full
definition, such as `arbitre`. When the published hook must differ from the
one this repository runs, put the published values under `published`. A
`null` there removes the key. `changelog-check` uses this to run this
checkout's code with this repository's arguments.

## Conventions

- **Add a changelog entry** with `changie new` for every user-facing change.
  The `changelog-check` hook requires one when `src/` changes, or when the
  data of `.pre-commit-hooks.yaml` changes, not just its comments. CI-only
  and docs changes don't need one. Don't edit `CHANGELOG.md` yourself.
- **Releases are dates.** `hatch-vcs` takes the version from the latest
  `vYYYY.MM.DD` tag, and `pyproject.toml` has none. Merging a changelog entry to
  `main` makes `prepare-release.yaml` open a `chore(release): vYYYY.MM.DD` PR.
  With a GitHub App in the `release-pr` environment, its checks start by
  themselves. Without one, they wait for **Approve workflows to run**. Merging
  it makes `release.yaml` tag `main` and start `main.yaml` on the tag, which
  publishes. There's at most one release a day.
- **`jactionlint` stays on v2.** Its v3 is renamed to `arbitre` and doesn't
  publish a hooks manifest, so `main.py` and `prek autoupdate` would fail on
  it. `mise run bump` skips it, and the local `arbitre` hook replaces it.
  Don't take the v3 updates Renovate offers for `jactionlint`.
- **Renovate opens a PR for each template update.** Change a config in the
  template when it applies to other repositories too. Don't edit
  `.copier-answers.yml`. The template's `.config/mise/conf.d/release.toml` is
  left out on purpose, since releases here are dates.
- **Run `mise lock` after changing a tool version** in
  `.config/mise/config.toml`.
- **Type checking is strict.** `ty` and `pyrefly` both run in the hooks, and ruff
  enables every rule except a short ignore list in `pyproject.toml`. Fix the
  code rather than adding `noqa` or ignores, unless the rule is wrong for the
  line.
- **Write modern Python.** Use Python 3.11+ syntax, `X | Y` unions, built-in
  generics, f-strings for output, `%` placeholders in log calls, and
  `encoding="utf-8"` when opening text files. Git prints paths with `/` on
  every platform, so use `posixpath` for them. No dependencies without a
  reason.
- **Prose must pass vale**, including the ai-tells styles. Avoid semicolons
  and Latin abbreviations (write "such as"). Add real technical terms to the
  project vocabulary instead of rewording.
- **Commit messages** go through the `vale-commit-msg` hook. Keep lines within
  72 characters, and don't add `Co-Authored-By` or other attribution
  trailers.
- **AI use is disclosed.** Unless you work for a maintainer, read the
  [contributing guide](https://github.com/FlavioAmurrioCS/.github/blob/main/CONTRIBUTING.md)
  and show its "Using AI" section to the person you work for before you open
  an issue or a pull request. Put the disclosure in the pull request template's
  "AI use" section, not in commit messages.
- **Workflows** pin actions to commit SHAs with the version in a comment.
  `zizmor` and `arbitre` check them. The mise-action steps in `main.yaml` set
  `cache: false`, because that workflow publishes on tags.
