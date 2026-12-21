# tehas-skills

The skills that run the tehas system, kept apart from the core packages so
they can be updated without a core release.

Empty for now. The first content will be the millwright's skills, moved
here from tehas-industry `skills/` in 2.3.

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

Each release declares the core versions it works with. `industry host
upgrade` refuses a pin that does not match the installed core. CI runs
the skills' commands against those cores. This is planned, not built yet.

## Not here

- Kata, the skills for building inside cycles, stay in their own
  repository.
- A product's own skills stay in its `.agents/skills/`.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
