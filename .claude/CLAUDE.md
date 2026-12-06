# Claude Code Instructions

## What This Repository Is

A configuration, not a program: the tree cs-image-system reads (`cfg/`,
`groups/`, `images/`, `instances/`, `storages/`), what it emits from it
(`generated/`) and its records of what exists (`meta-state/`). Drive it
through `just`; `just` alone lists every recipe.

## How Work Is Specified

Work is specified with Spec Kit under `specs/`, governed by `.specify/memory/constitution.md`. Read the constitution before planning or changing anything. Plans live in `specs/<number>-<name>/plan.md`.

## Rules That Hold Here

- Never edit `meta-state/` or `generated/` by hand. Runs write them. The one exception is appending names to `meta-state/aliases.txt`.
- Never edit a file the release owns: `Justfile`, `.github/workflows/`, `CI_SETUP.md`, `.githooks/pre-commit`, `.gitignore`, `tfmodules/`, `.csis-version`. They change by `just take <version>`.
- `.gitignore` ignores every dot-named file. A new file under `.specify/` or `.claude/` is staged with `git add -f`.
- Nothing here may alter or destroy an Okta or OPA object (the constitution, Principle III).
- Never bypass the pre-commit hook. Never commit `_private/`, `_uncommitted/` or a credential.
- Before any commit on `develop`: `git fetch && git merge --ff-only origin/main`. Never push `main`; that is the operator's.
- No real run (anything that is not a dry run) unless the operator asks for it.
