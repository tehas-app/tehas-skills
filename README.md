# tehas-skills

The skills that run the tehas system, kept apart from the core packages so
they can be updated without a core release.

Today it holds the millwright's ten skills under `skills/`, copied byte
for byte from tehas-industry v2.2.0-beta.4. [SOURCE.md](SOURCE.md) names
where they came from and lists every file with its sha256 and executable bit; CI fails when
the tree differs from it. A change to a skill is made in tehas-industry
and comes here by a new copy of a released tag. tehas-industry still
ships its own copy; nothing makes these the default of any industry yet.

The millwright's own tests run with a released `industry-millwright`:

```sh
scripts/test-skills.sh path/to/industry-millwright
```

## How an industry will get them

Planned, not built yet (tehas-app/tehas-industry#3149): each
tehas-industry release will name a tested tehas-skills tag as its
default, and an operator will be able to pin another tag in
`industry.toml`:

```toml
[[skills]]
repo = "tehas-app/tehas-skills"
ref = "v1.0.0"
path = "skills"
```

`industry host upgrade` will install the pinned tag. Until then an
industry runs the skills it ships in its own package.

## Which cores a release works with

Each release declares the core versions it works with in
[compat.toml](compat.toml), one `[[core]]` table for each core the skills
call:

- `tested`: the core releases, by tag, that CI ran the skills against
  and found green;
- `works`: the SemVer range the release claims, never wider than the
  minor line of `tested`; `<2.3.0` leaves out 2.3.0's pre-releases too;
- a leg that ran only against fixtures, not a released core, is marked
  `tested-by = "fixtures"` with its tags in `fixtures`, and does not
  count as tested: its tags never stand in `tested`, and a core with no
  tag in `tested` claims no `works`.

`scripts/check_compat.py` checks these rules in CI. CI's `compat` job
runs the skills against each tag in `tested`: it downloads the core's
public release, checks its sha256 and its minisign signature against the
key the core publishes, and then runs the millwright's tests with the
released tehas-industry, or the adapter's read verbs over MCP against the
released tehas-factory's own MCP server on a fixture store. In 2.3,
`industry host upgrade` will refuse a pin that does not match the
installed core.

## Releases

Each release tag gets a GitHub release with `tehas-skills-<tag>.tar.gz`
(the skills, `SOURCE.md` and `compat.toml` under one top folder), its
`.sha256`, and `compat.toml`. A tag with a hyphen, such as
`v1.0.0-alpha.1`, is a pre-release.

## Not here

- Kata, the skills for building inside cycles, stay in their own
  repository.
- A product's own skills stay in its `.agents/skills/`.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
