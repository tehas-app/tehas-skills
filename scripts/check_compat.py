#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""The compat.toml check of the `docs` job: the manifest of which tehas
cores this release works with keeps its rules.

    check_compat.py [--root DIR] [--matrix]

compat.toml has `schema = 1`, a `[source]` table, and one `[[core]]`
table for each core the skills call:

    [source]
    repo = "tehas-app/tehas-industry"
    tag = "v2.2.0-beta.4"
    commit = "<40 hex digits>"

    [[core]]
    repo = "tehas-app/tehas-industry"
    works = ">=2.2.0-beta.4, <2.3.0"
    tested = ["v2.2.0-beta.4"]
    needs = ["industry-millwright"]

The rules, each fault named:

- `[source]` names the repository, tag and commit that SOURCE.md names.
- Each core's `repo` is `owner/name` and named once.
- `tested` lists the releases the `compat` job ran green against the
  released core, by tag (`vX.Y.Z` or `vX.Y.Z-pre`). The `compat` job is
  a matrix over these tags, so a tag added here is run by the pull
  request that adds it, and nothing else moves `tested`.
- A leg that ran on fixtures, not on the released core, does not move
  `tested`: its tags go in `fixtures`, and the core says
  `tested-by = "fixtures"`. `tested-by` is `"release"` (the default) or
  `"fixtures"`; `fixtures` is given exactly when it is `"fixtures"`. A
  tag never stands in both `tested` and `fixtures`, and a core marked
  `tested-by = "fixtures"` lists no tag in `tested`.
- `works` is a SemVer range: a lower bound `>=V` or `>V` and an upper
  bound `<V` or `<=V`, comma-separated, pre-releases named in full. An
  upper bound `<X.Y.Z` leaves out the pre-releases of X.Y.Z too, so
  `<2.3.0` does not let 2.3.0-beta.1 in. Every tag in `tested` and
  `fixtures` lies in it.
- `works` claims a range only on `tested` tags, never on fixtures: the
  range lies on one minor line `X.Y`, the line of a tag in `tested`. Its
  lower bound is on `X.Y`, its upper bound at most `<X.(Y+1).0`. A core
  whose `tested` is empty claims no `works`: fixtures alone support
  nothing.
- `needs` and `reach` are lists of names; `reach` holds `mcp` or `ssh`.

compat.toml must be here once `skills/` or SOURCE.md is: a copy of the
skills says which cores it works with.

With --matrix it prints, instead, the `tested` tags as JSON for the
`compat` job: `[{"repo": ..., "tag": ...}, ...]`, each one a tag that lies
in its core's `works`. With --notes FILE it
checks too that the release notes in FILE say so of each core tested
only on fixtures: a line names its repo and the word `fixtures`.

Exit status: 0 when compat.toml keeps the rules (or neither it, `skills/`
nor SOURCE.md is here), 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from dataclasses import dataclass

import check_source

MANIFEST = "compat.toml"
TAG = re.compile(r"^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?$")
VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
COMPARATOR = re.compile(r"^(>=|>|<=|<)\s*(\S+)$")
REACH = ("mcp", "ssh")
TESTED_BY = ("release", "fixtures")


@dataclass(frozen=True, order=False)
class Version:
    major: int
    minor: int
    patch: int
    pre: tuple[str, ...]

    def key(self) -> tuple[int, int, int, int, tuple[tuple[int, int, str], ...]]:
        """SemVer precedence: a pre-release sorts below its release, and
        its numeric parts below its words."""
        parts = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in self.pre)
        return (self.major, self.minor, self.patch, 0 if self.pre else 1, parts)

    def line(self) -> tuple[int, int]:
        return (self.major, self.minor)


def version(text: str, pattern: re.Pattern[str] = VERSION) -> Version | None:
    m = pattern.match(text)
    if not m:
        return None
    pre = tuple(m.group(4).split(".")) if m.group(4) else ()
    if any(p == "" or (p.isdigit() and len(p) > 1 and p.startswith("0")) for p in pre):
        return None
    return Version(int(m.group(1)), int(m.group(2)), int(m.group(3)), pre)


def tag(text: str) -> Version | None:
    return version(text, TAG)


@dataclass(frozen=True)
class Range:
    low: Version
    low_inclusive: bool
    high: Version
    high_inclusive: bool

    def holds(self, v: Version) -> bool:
        if (not self.high_inclusive and not self.high.pre and v.pre
                and (v.major, v.minor, v.patch) == (self.high.major, self.high.minor, self.high.patch)):
            return False  # <X.Y.Z leaves out X.Y.Z's pre-releases
        lo, hi, k = self.low.key(), self.high.key(), v.key()
        above = k >= lo if self.low_inclusive else k > lo
        below = k <= hi if self.high_inclusive else k < hi
        return above and below


def parse_range(text: str) -> Range | str:
    """The range, or why it is not one."""
    low: tuple[Version, bool] | None = None
    high: tuple[Version, bool] | None = None
    for part in (p.strip() for p in text.split(",")):
        m = COMPARATOR.match(part)
        v = version(m.group(2)) if m else None
        if not m or v is None:
            return f"{part!r} is not a comparator such as >=2.2.0-beta.4 or <2.3.0"
        if m.group(1).startswith(">"):
            if low is not None:
                return "two lower bounds"
            low = (v, m.group(1) == ">=")
        else:
            if high is not None:
                return "two upper bounds"
            high = (v, m.group(1) == "<=")
    if low is None or high is None:
        return "needs a lower bound (>= or >) and an upper bound (< or <=)"
    return Range(low[0], low[1], high[0], high[1])


def on_line(r: Range, line: tuple[int, int]) -> bool:
    """Whether every version in the range is on minor line X.Y."""
    major, minor = line
    if r.low.line() != line:
        return False
    if r.high.line() == line:
        return True
    ceiling = Version(major, minor + 1, 0, ())
    return r.high == ceiling and not r.high_inclusive


def strings(value: object) -> list[str] | None:
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return [str(x) for x in value]
    return None


def check_core(n: int, core: dict[str, object]) -> list[str]:
    where = f"{MANIFEST}: core {n}"
    faults: list[str] = []
    repo = core.get("repo")
    if not isinstance(repo, str) or not REPO.match(repo):
        return [f"{where}: repo {repo!r} is not owner/name"]
    where = f"{MANIFEST}: core {repo}"
    known = {"repo", "works", "tested", "tested-by", "fixtures", "needs", "reach"}
    for key in sorted(set(core) - known):
        faults.append(f"{where}: unknown key {key!r}")
    lists: dict[str, list[str]] = {}
    for key in ("tested", "fixtures", "needs", "reach"):
        if key not in core:
            lists[key] = []
            continue
        got = strings(core[key])
        if got is None:
            faults.append(f"{where}: {key} is not a list of strings")
            got = []
        if len(set(got)) != len(got):
            faults.append(f"{where}: {key} names a value twice")
        lists[key] = got
    if "tested" not in core:
        faults.append(f"{where}: no tested list (an empty one is written tested = [])")
    by = core.get("tested-by", "release")
    if by not in TESTED_BY:
        faults.append(f"{where}: tested-by {by!r} is not \"release\" or \"fixtures\"")
    elif by == "fixtures" and not lists["fixtures"]:
        faults.append(f"{where}: tested-by = \"fixtures\" and no fixtures tags")
    elif by == "release" and "fixtures" in core:
        faults.append(f"{where}: fixtures tags, and tested-by is not \"fixtures\"")
    for value in lists["reach"]:
        if value not in REACH:
            faults.append(f"{where}: reach {value!r} is not one of {', '.join(REACH)}")
    tags: dict[str, list[Version]] = {"tested": [], "fixtures": []}
    for key in tags:
        for text in lists[key]:
            v = tag(text)
            if v is None:
                faults.append(f"{where}: {key} {text!r} is not a release tag vX.Y.Z or vX.Y.Z-pre")
            else:
                tags[key].append(v)
    both = [t for t in lists["tested"] if t in lists["fixtures"]]
    for text in both:
        faults.append(f"{where}: {text} stands in both tested and fixtures; "
                      "a fixtures leg does not move tested")
    if by == "fixtures" and lists["tested"]:
        faults.append(f"{where}: tested-by = \"fixtures\" and tested lists {', '.join(lists['tested'])}; "
                      "a fixtures leg does not move tested")
    works = core.get("works")
    if not lists["tested"]:
        if works is not None:
            faults.append(f"{where}: works {works!r} claims a range no tested tag supports "
                          "(fixtures alone support nothing)")
        return faults
    if not isinstance(works, str):
        faults.append(f"{where}: no works range")
        return faults
    r = parse_range(works)
    if isinstance(r, str):
        faults.append(f"{where}: works {works!r}: {r}")
        return faults
    for key, found in tags.items():
        for text, v in zip(lists[key], found):
            if not r.holds(v):
                faults.append(f"{where}: {key} {text} is not in works {works!r}")
    support = tags["tested"]
    if support and not any(on_line(r, v.line()) for v in support):
        lines = ", ".join(sorted({f"{v.major}.{v.minor}" for v in support}))
        faults.append(f"{where}: works {works!r} reaches past the minor line of its tested tags ({lines})")
    return faults


def check_manifest(doc: dict[str, object], source: dict[str, str] | None) -> list[str]:
    faults: list[str] = []
    for key in sorted(set(doc) - {"schema", "source", "core"}):
        faults.append(f"{MANIFEST}: unknown key {key!r}")
    if doc.get("schema") != 1:
        faults.append(f"{MANIFEST}: schema is {doc.get('schema')!r}, not 1")
    src = doc.get("source")
    if not isinstance(src, dict):
        faults.append(f"{MANIFEST}: no [source] table")
    else:
        if not isinstance(src.get("commit"), str) or not HEX40.match(str(src.get("commit"))):
            faults.append(f"{MANIFEST}: source commit {src.get('commit')!r} is not 40 hex digits")
        if not isinstance(src.get("tag"), str) or tag(str(src.get("tag"))) is None:
            faults.append(f"{MANIFEST}: source tag {src.get('tag')!r} is not a release tag")
        if source is not None:
            for mine, theirs in (("repo", "repository"), ("tag", "tag"), ("commit", "commit")):
                if src.get(mine) != source.get(theirs):
                    faults.append(f"{MANIFEST}: source {mine} {src.get(mine)!r}, "
                                  f"{check_source.SOURCE} says {source.get(theirs)!r}")
    cores = doc.get("core")
    if not isinstance(cores, list) or not cores:
        faults.append(f"{MANIFEST}: no [[core]] table")
        return faults
    seen: set[str] = set()
    for n, core in enumerate(cores, start=1):
        if not isinstance(core, dict):
            faults.append(f"{MANIFEST}: core {n} is not a table")
            continue
        repo = core.get("repo")
        if isinstance(repo, str):
            if repo in seen:
                faults.append(f"{MANIFEST}: core {repo} is named twice")
            seen.add(repo)
        faults.extend(check_core(n, core))
    return faults


def load(root: str) -> dict[str, object] | str:
    try:
        with open(os.path.join(root, MANIFEST), "rb") as f:
            return dict(tomllib.load(f))
    except tomllib.TOMLDecodeError as e:
        return f"{MANIFEST}: not TOML: {e}"


def source_origin(root: str) -> dict[str, str] | None:
    path = os.path.join(root, check_source.SOURCE)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return check_source.parse(f.read()).origin


def check(root: str) -> list[str]:
    if not os.path.isfile(os.path.join(root, MANIFEST)):
        copied = []
        if os.path.isdir(os.path.join(root, check_source.TREE)):
            copied.append(f"{check_source.TREE}/")
        if os.path.isfile(os.path.join(root, check_source.SOURCE)):
            copied.append(check_source.SOURCE)
        if copied:
            return [f"{MANIFEST}: not here, and {' and '.join(copied)} {'are' if len(copied) > 1 else 'is'}"]
        return []
    doc = load(root)
    if isinstance(doc, str):
        return [doc]
    return check_manifest(doc, source_origin(root))


def matrix(doc: dict[str, object]) -> list[dict[str, str]]:
    """The (repo, tag) pairs of every core's `tested` list, each a tag that
    lies in the core's `works`."""
    out: list[dict[str, str]] = []
    cores = doc.get("core")
    for core in cores if isinstance(cores, list) else []:
        if not isinstance(core, dict) or not isinstance(core.get("repo"), str):
            continue
        works = core.get("works")
        r = parse_range(works) if isinstance(works, str) else None
        if not isinstance(r, Range):
            continue
        for text in strings(core.get("tested", [])) or []:
            v = tag(text)
            if v is not None and r.holds(v):
                out.append({"repo": str(core["repo"]), "tag": text})
    return out


def notes_faults(doc: dict[str, object], text: str, where: str) -> list[str]:
    """The release notes say which cores were tested only on fixtures:
    each such core's repo and the word `fixtures` stand on one line."""
    faults: list[str] = []
    lines = text.split("\n")
    cores = doc.get("core")
    for core in cores if isinstance(cores, list) else []:
        if not isinstance(core, dict) or core.get("tested-by") != "fixtures":
            continue
        repo = str(core.get("repo"))
        if not any(repo in line and "fixtures" in line for line in lines):
            faults.append(f"{where}: does not say that {repo} was tested only on fixtures "
                          f"(a line naming {repo} and `fixtures`)")
    return faults


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the repository's root (default: here)")
    ap.add_argument("--matrix", action="store_true", help="print the tested tags as JSON for the compat job")
    ap.add_argument("--notes", metavar="FILE",
                    help="also check that the release notes in FILE name each core tested only on fixtures")
    a = ap.parse_args(argv)
    faults = check(a.root)
    if not faults and a.notes:
        doc = load(a.root) if os.path.isfile(os.path.join(a.root, MANIFEST)) else {}
        try:
            with open(a.notes, encoding="utf-8") as f:
                faults = notes_faults(doc if isinstance(doc, dict) else {}, f.read(), a.notes)
        except OSError as e:
            faults = [f"{a.notes}: cannot be read: {e.strerror}"]
    for fault in faults:
        print(fault)
    if faults:
        print(f"compat: {len(faults)} faults", file=sys.stderr)
        return 1
    if a.matrix:
        doc = load(a.root) if os.path.isfile(os.path.join(a.root, MANIFEST)) else {}
        print(json.dumps(matrix(doc) if isinstance(doc, dict) else []))
        return 0
    print(f"compat: ok; {MANIFEST} keeps its rules" if os.path.isfile(os.path.join(a.root, MANIFEST))
          else f"compat: no {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
