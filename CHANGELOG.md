# system-hooks Change Log

## v2026.12.29 - 2026-12-29

### Added

- `golangci-lint-full`, `golangci-lint-fmt` and `golangci-lint-config-verify` hooks for Go. Upstream's `golangci-lint` hook is left out, since it only checks changes since the last commit.

### Changed

- Internal type fixes in `changelog-check` for `ty` 1.5. It works as before.

## v2026.12.25 - 2026-12-25

### Changed

- This repository's `renovate-config-validator` check runs on Node.js 26.15.1. Published hooks are unchanged.
- Bump hook versions.

## v2026.12.24 - 2026-12-24

### Fixed

- `changelog-check` finds changed files on Windows, where it compared `\` paths with `/` patterns.

## v2026.12.21 - 2026-12-21

### Added

- The `vp-check` hook, for Vite+ (local, since upstream publishes no hooks).
- The `changelog-check` hook, which requires a changelog entry when watched files change.
- A "Changelog" section from `changelog-check` for the `sticky-comment` action in GitHub Actions.

## v2026.12.20 - 2026-12-20

### Added

- The `arbitre` hook, for the renamed `jactionlint` v3 (local, since upstream publishes no hooks).

### Changed

- `betterleaks` v2, which needs `bash` and no longer finds configuration files automatically.
- Bump hook versions.

### Deprecated

- The `jactionlint` hook. It stays at v2.7.2, the last version under that name. Use `arbitre`.

## v2026.12.09 - 2026-12-09

### Added

- The `vale-sync` hook, which installs the packages a Vale configuration names.

### Changed

- Bump hook versions.

## v2026.11.27 - 2026-11-27

### Changed

- Bump hook versions, including `shuck` and `tombi` past their held versions (#16).

## v2026.11.16 - 2026-11-16

### Added

- `mise-fmt`, `mise-lock` and `changie-check` hooks (#14).

### Changed

- Bump hook versions (#14).

## v2026.11.08 - 2026-11-08

### Changed

- Bump hook versions (#13).

## v2026.10.24 - 2026-10-25

### Added

- `gitleaks`, `betterleaks`, `trufflehog` and `ripsecrets` secret scanning hooks (#12).

### Changed

- Bump hook versions (#12).

## v2026.10.21 - 2026-10-21

### Added

- `ryl-check`, `ryl-format`, `ryl-check-markdown` and `ryl-format-markdown` hooks (#11).

### Changed

- Bump hook versions (#11).

### Removed

- **Breaking:** the `ryl` and `ryl-markdown` hook ids and their `mise-` variants. Rename them to `ryl-check` and `ryl-check-markdown` (#11).

## v2026.10.16 - 2026-10-15

### Added

- `pyrefly-check` hook (#10).

### Changed

- `.pre-commit-hooks.yaml` output is sorted and stable between updates, so vendored copies diff cleanly (#10).
- Bump hook versions (#10).

## v2026.10.11 - 2026-10-10

### Added

- `jactionlint` hook (#9).

### Changed

- Bump hook versions (#9).

## v2026.10.08 - 2026-10-08

### Added

- `taplo-format` and `taplo-lint` hooks (#8).
- A `mise run bump` task that updates upstream revs and regenerates the hooks (#8).

### Changed

- `ty` no longer passes `--ty-version`, so it uses the project's `ty` (#8).
- Bump hook versions (#8).

## v2026.09.29 - 2026-09-28

### Added

- JSON Schema, `pre-commit-hooks`, `uv`, `uv-to-pipfile` and Renovate hooks (#7).

## v2026.09.28 - 2026-09-28

### Added

- System hooks generated from upstream pre-commit hooks, each with a `mise-` variant that runs through `mise exec` (#2).

### Fixed

- The release workflow skips creating a GitHub Release that already exists, so the signed distributions are still uploaded (#3).
