# Changelog

tehas-skills' changes, one section per release, newest first. The notes
of each release are on the repository's
[releases page](https://github.com/tehas-app/tehas-skills/releases).

## Unreleased

### Changes

- The repository names tehas-standard std5 in `.tehas/tehas.toml`, and AGENTS.md says which parts of it apply to a skills repository
- CI checks every shell script with shellcheck (with `--norc` and an empty `SHELLCHECK_OPTS`, and no `.shellcheckrc` allowed in the tree) and the Python checkers with mypy in the `types` job, and the markdown's links, front matter and named files in the `docs` job
- `skills/` holds the millwright's ten skills, copied byte for byte from tehas-industry v2.2.0-beta.4; `SOURCE.md` lists each file with its sha256 and its executable bit, and the `docs` job checks the tree against it
- `scripts/test-skills.sh` runs the millwright's own tests with a released `industry-millwright`
- `compat.toml` says which cores the skills work with: tehas-industry v2.2.0-beta.4 and tehas-factory v2.2.0-beta.3 tested, each on its 2.2 line; the `docs` job checks its rules: a fixtures leg never moves `tested` and supports no `works`, `<X.Y.0` leaves out the pre-releases of X.Y.0, and `compat.toml` must be there beside a copy of the skills
- CI's `compat` job runs the skills against each tested core release, downloaded from GitHub and checked by its sha256 and minisign signature
- A release tag publishes the skills as a tarball with its sha256, and `compat.toml`; a tag with a hyphen is a pre-release
