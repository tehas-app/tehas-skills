# tehas-skills

The skills that run the tehas system, kept apart from the core packages so
they can be updated without a core release.

Today it holds the millwright's ten skills under `skills/`, copied byte
for byte from tehas-industry v2.2.0-beta.4. [SOURCE.md](SOURCE.md) names
where they came from and lists every file with its sha256; CI fails when
the tree differs from it. A change to a skill is made in tehas-industry
and comes here by a new copy of a released tag. tehas-industry still
ships its own copy; nothing makes these the default of any industry yet.

The millwright's own tests run with a released `industry-millwright`:

```sh
scripts/test-skills.sh path/to/industry-millwright
```

## How an industry gets them

Each tehas-industry release names a tested tehas-skills tag as its
default. An operator can pin another tag in `industry.toml`:

```toml
[[skills]]
repo = "tehas-app/tehas-skills"
ref = "v1.0.0"
path = "skills"
```

`industry host upgrade` installs the pinned tag.

## Which cores a release works with

Each release declares the core versions it works with in
[compat.toml](compat.toml), one `[[core]]` table for each core the skills
call:

- `tested`: the core releases, by tag, that CI ran the skills against
  and found green;
- `works`: the SemVer range the release claims, never wider than the
  minor line of `tested`;
- a leg that ran only against fixtures, not a released core, is marked
  `tested-by = "fixtures"` with its tags in `fixtures`, and does not
  count as tested.

`scripts/check_compat.py` checks these rules in CI. In 2.3, `industry
host upgrade` will refuse a pin that does not match the installed core.

## Not here

- Kata, the skills for building inside cycles, stay in their own
  repository.
- A product's own skills stay in its `.agents/skills/`.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
