# AGENTS.md

This repository follows tehas-standard std5 (`.tehas/tehas.toml`):
https://github.com/tehas-app/tehas-standard/tree/std5/std5

Rules for agents working in this repository.

## What this is

tehas-skills holds the skills that run the tehas system, kept apart from
the core packages so they can be updated without a core release. Today it
holds the millwright's skills, copied from tehas-industry. It holds no
program: its scripts are shell, and its own checkers are Python.

## What of std5 applies here

std5 says it plainly: "Skills, prose and settings repositories are out of
scope" (std5/coding.md section 1, Scope). This repository is a skills
repository, so it keeps only the parts of std5 that fit one, and says so
here.

Kept:

- **Typed sources** (coding standard R12), for the two languages here, in
  the CI job named `types`:
  - Shell: every shell script (a `.sh` file, or a file whose `#!` names
    sh, bash, dash or ksh) is checked by `shellcheck`, pinned at 0.11.0,
    at its default severity, by `scripts/check_shell.py`, with `--norc`
    and an empty `SHELLCHECK_OPTS`. A `.shellcheckrc` anywhere in the
    tree is a fault.
  - `sh-escape`, a `# shellcheck disable` line, is max 0 in new code. The
    scripts copied from tehas-industry are counted as a ratchet in
    `scripts/sh-escape.max`, and their shellcheck findings in
    `scripts/shellcheck.max`. A script not listed there has a max of 0.
    A count only falls: the check fails when a count is below its max,
    and the max is then lowered.
  - Python: the checkers in `scripts/` are Python 3.11, clean under
    `mypy --strict`. `py-escape` (`# type: ignore`, `Any`) is max 0.
- **Repository conventions** (std5/repository.md), where they fit: the
  pointer `.tehas/tehas.toml`; this file; `CHANGELOG.md`; `LICENSE` and
  `NOTICE`; the release tags and their stages (section 7: `-alpha.N`,
  `-beta.N`, `-rc.N`, final); the shape of the release notes (section 7,
  Release notes); commits and pull requests (section 8); gate files in
  pull requests of their own.

Out of scope, by std5's own words above, so not kept: the architecture
rules of the coding standard other than R12, the architecture test and
its job (`scripts/architecture.py`, `.tehas/architecture.toml`),
`docs/architecture.md` and its grades, decision records, external
contracts (`api/`, surface lists), proofs and property tests, plugins,
the oracle and jigs. The pointer vendors nothing and lists no toolchain.

## The `docs` checks

std5 has no checker for markdown, so this repository has its own, run in
the CI job named `docs`:

- `scripts/check_docs.py`: every relative link in every `.md` file points
  at a file or folder that is here, inside the repository; each
  `SKILL.md` opens with a front matter that gives `name` and
  `description`; and every file a `SKILL.md` names in a code span (a
  relative path that starts with `../` or with a folder beside the
  `SKILL.md`) is here, inside the repository.
- `scripts/check_source.py`: `skills/` is, byte for byte, the copy that
  `SOURCE.md` names: every file is in its table with its sha256 and its
  executable bit, and no other file is in the tree.
- `scripts/check_compat.py`: `compat.toml` keeps its rules: its
  `[source]` is SOURCE.md's; each core's `tested` tags lie in its `works`
  range, and `works` stays on the minor line of `tested` (`<2.3.0` leaves
  out 2.3.0's pre-releases); a leg run only on fixtures is marked
  `tested-by = "fixtures"` and does not move `tested`, and a core with no
  `tested` tag claims no `works`. compat.toml must be here once `skills/`
  or SOURCE.md is. Only a green `compat` run moves `tested`.
- The tests of the checkers, `scripts/*_test.py`.

The standard line for hand-offs:
`standard https://github.com/tehas-app/tehas-standard@std5 checks types,docs,sh-escape`.

Run them here as CI does:

```sh
python3 -m unittest discover -s scripts -p '*_test.py'
mypy --strict --python-version 3.11 scripts
python3 scripts/check_shell.py
python3 scripts/check_docs.py
python3 scripts/check_source.py
python3 scripts/check_compat.py
```

The millwright's own tests run with a released `industry-millwright`:
`scripts/test-skills.sh <industry-millwright>`.

## The `compat` job

CI's `compat` job runs one leg for each tag in a `tested` list of
`compat.toml`: `scripts/compat-leg.sh <repo> <tag> <work dir>`, the same
on a person's machine (it needs curl, minisign and Python 3.11).
`scripts/fetch-core.sh` downloads the core's public release and checks
its `.sha256`, and its `.minisig` against the key in
`scripts/core-keys.txt`, which must be the key the core publishes at that
tag. The industry leg runs the millwright's tests with the released
`industry-millwright`; the factory leg starts the release's own MCP
server on the loopback with the fixture store in
`scripts/fixtures/factory-store` and runs the adapter's read verbs over
MCP (`scripts/compat-factory.sh`).

## Releases

A tag `vX.Y.Z`, `vX.Y.Z-alpha.N`, `-beta.N` or `-rc.N` starts
`.github/workflows/release.yml`: the checks and the compat legs again,
then, once the `release` environment is approved, a GitHub release with
`tehas-skills-<tag>.tar.gz` (`scripts/release-tarball.sh`), its
`.sha256` and `compat.toml`. A tag with a hyphen is a pre-release. The
notes are `notes/<tag>.md` in the tagged commit, and say which cores were
tested only on fixtures, if any. A pre-alpha tag starts no release.

## Hard rules

1. **`skills/` is a copy.** Its files are tehas-industry's, byte for
   byte, at the tag `SOURCE.md` names. Never edit a file under `skills/`
   here. A change is made in tehas-industry and comes here by a new copy
   of a released tag, with `SOURCE.md` written again in the same commit.
2. **Tags in prose, hashes only as data.** README, this file, the
   changelog and commit messages name releases by their tags. A commit
   hash or a sha256 stands only as data: in `SOURCE.md`'s table and in
   `compat.toml`.
3. **No secrets.** CI reads only public releases and uses no secret.
4. **Nothing merges on its own.** Open a pull request and stop. Tags and
   releases are the owner's.
5. **Gate files** change only in a pull request of their own:
   `.github/`, `.tehas/`, this file, and `scripts/*.max`.

## Commits

Plain messages that say what changed and why, in simple English. No
tool-generated trailers or footers.
