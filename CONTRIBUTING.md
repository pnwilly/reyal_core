# Contributing to Reyal

## Source of Truth

`CONTRIBUTING.md` is the single source of truth for project workflow and contribution rules.

## Git Workflow

Use GitHub Flow with one permanent branch per Frappe version:

- `v16` for Frappe v16; the default branch, where new work goes
- `v15` for Frappe v15; fixes for sites still on v15

Both are protected: changes reach them only through pull requests whose required checks pass.

### Starting work

Branch from the version branch your change targets, here `v16`:

```bash
git checkout v16
git pull origin v16
git checkout -b feat/my-change
```

A change both versions need goes in two pull requests, one per branch.

Branch prefixes:

- `feat/` for new functionality
- `fix/` for bug fixes
- `chore/` for maintenance/config/dependency work
- `refactor/` for structure-only changes (no behavior change)

### Committing

```bash
git add <specific-files>
git commit -m "type: short description"
```

Commit types: `feat`, `fix`, `bump`, `chore`, `refactor`, `docs`.

### Local quality checks

Run these checks before opening a pull request:

```bash
uv run --with ruff ruff check .
uv run --with ruff ruff format --check .
uv run --with pytest pytest
```

Ruff checks Python lint rules and formatting; pytest runs the automated test suite.

`pre-commit install` adds [repokit](https://github.com/pnwilly/repokit)'s hooks, which block secrets, real-site identifiers and tool attribution before a commit exists. The identifier patterns are private: keep them in `~/.config/identifiers/reyal`, never in the repository. CI runs the same checks on every PR from the `IDENTIFIER_PATTERNS` secret.

### Pull requests

- Never push directly to `v15` or `v16`.
- Open a PR for every change, targeting the version branch it was branched from.
- Before opening a PR, run local validation on your target site:

```bash
bench --site <site> migrate
bench --site <site> clear-cache
bench restart
```

- Confirm your feature works locally after these commands.
- If the target branch moved while you were working, rebase before opening/updating the PR:

```bash
git fetch origin
git rebase origin/v16
```

### After merge

Delete the feature branch locally and on origin.

## Data from Real Sites

This repository is public. Nothing that identifies a real person, business or record may enter it. That covers code, comments, tests, fixtures, patches, docs and `CHANGELOG.md`, and also commit messages, branch names, PR titles and descriptions, review comments and issues, which stay public even after the code changes.

Keep out:

- names of people, customers, suppliers, employees and companies from any site
- email addresses, phone numbers, tax PINs, ID or bank numbers, and street addresses
- document names and IDs from a site, such as a Customer `C…` or an invoice number
- site hostnames, mail domains, amounts, counts and dates taken from a site's data

Use invented stand-ins instead:

- domains reserved for examples (`example.com`, `*.example`, `*.test`)
- made-up names, such as Acme, Northwind or Jane Doe
- placeholder IDs, such as `C0001`

Describe a bug by its behaviour ("an email to a company's own address linked its internal customer"), not by the record where it showed up. When a change needs the real record to explain it, put that in the private ticket or chat, not the repository.

Naming-series formats such as `SPR-.PROMYY.PROMMM.#` and made-up examples of them are fine, and so is the copyright and authorship already in `license.txt` and the app metadata.

Git history is permanent: a leak that reaches a version branch can only be fixed going forward. Check the staged diff, the commit message and the PR description before pushing. When a new identifier turns up, add its pattern to both `~/.config/identifiers/reyal` and the `IDENTIFIER_PATTERNS` secret.

## Versioning and Releases

Releases follow repokit's [Release cadence](https://github.com/pnwilly/repokit#release-cadence): at most one a day.

- A PR adds its notes to `CHANGELOG.md` under `## [Unreleased]`.
- The last PR to merge on a day with unreleased work ends with `bump: version X`. A second release the same day is only for a fix to a production blocker.
- The bump commit sets `__version__` in `reyal_core/__init__.py` and renames `## [Unreleased]` to `## [X] - <date>`.
- The Checks workflow's release-status summary reports the code lines, new patches and commits since the last tag, and whether a release is due.
- Use each version number once across both branches: check `git tag` and both branches' `CHANGELOG.md` before bumping, so a `v15` fix never reuses a number already taken on `v16`.
- Keep `CHANGELOG.md` updated.
- When a push to `v15` or `v16` changes `__version__`, the Tag Release workflow tags that commit `v<version>`. It fails, without tagging, if the tag already exists on another commit.

## Deployment

After merging to a version branch, on each site running that Frappe version:

```bash
bench --site <site> migrate
bench --site <site> clear-cache
bench restart
```

## AI Assistant Instruction Files

Local AI assistant files (for example `CLAUDE.md` and `CODEX.md`) are allowed for personal tooling, but:

- They must be derived from this `CONTRIBUTING.md`.
- They must not contain extra policy that conflicts with this file.
- They must never be tracked or pushed to GitHub.

This repository ignores these local files via `.gitignore`.

If one is ever tracked by mistake, untrack it without deleting your local copy:

```bash
git rm --cached CLAUDE.md CODEX.md
```
