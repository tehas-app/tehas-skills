#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""The SOURCE.md check of the `docs` job: `skills/` is the copy SOURCE.md
says, byte for byte.

    check_source.py [--root DIR]

SOURCE.md names where the copy came from, in rows `| repository | ... |`,
`| tag | ... |` and `| commit | ... |`, and lists every copied file in rows
`` | `skills/<path>` | `<mode>` | `<sha256>` | ``, where the mode is `x`
for a file the source has executable and `-` for one it has not. The
check fails, naming each fault, when:

- a row of where it came from is missing, or the commit is not 40 hex
  digits;
- a file row's mode is not `x` or `-`, its sha256 is not 64 hex digits,
  or a path is listed twice or lies outside `skills/`;
- a listed file is not in the tree, its bytes have another sha256, or its
  executable bit is not the one listed;
- a file in `skills/` is not listed, or is not a plain file (a symlink).

A file's mode is `x` when its owner may run it (the `100755` of git) and
`-` otherwise (`100644`).

With neither SOURCE.md nor `skills/` there, nothing is copied yet and the
check passes. Exit status: 0 when the tree is the copy, 1 otherwise.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import stat
import sys
from dataclasses import dataclass, field

SOURCE = "SOURCE.md"
TREE = "skills"
ROW = re.compile(r"^\|(.*)\|\s*$")
FILE_ROW = re.compile(r"^`(skills/[^`]*)`$")
MODES = ("x", "-")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
ORIGIN = ("repository", "tag", "commit")


@dataclass
class Source:
    origin: dict[str, str] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)
    modes: dict[str, str] = field(default_factory=dict)
    faults: list[str] = field(default_factory=list)


def unquote(cell: str) -> str:
    return cell[1:-1] if len(cell) >= 2 and cell.startswith("`") and cell.endswith("`") else cell


def parse(text: str) -> Source:
    """SOURCE.md's rows of where the copy came from and of its files."""
    src = Source()
    for number, line in enumerate(text.split("\n"), start=1):
        m = ROW.match(line)
        if not m:
            continue
        raw = [c.strip() for c in m.group(1).split("|")]
        cells = [unquote(c) for c in raw]
        path = FILE_ROW.match(raw[0])
        if path:
            name = path.group(1)
            if ".." in name.split("/") or name.endswith("/"):
                src.faults.append(f"{SOURCE}:{number}: {name}: not a file under {TREE}/")
            elif name in src.files:
                src.faults.append(f"{SOURCE}:{number}: {name}: listed twice")
            elif len(cells) != 3:
                src.faults.append(f"{SOURCE}:{number}: {name}: not a row of path, mode and sha256")
            elif cells[1] not in MODES:
                src.faults.append(f"{SOURCE}:{number}: {name}: mode {cells[1]!r} is not x or -")
            elif not HEX64.match(cells[2]):
                src.faults.append(f"{SOURCE}:{number}: {name}: {cells[2]!r} is no sha256")
            else:
                src.files[name] = cells[2]
                src.modes[name] = cells[1]
        elif len(cells) == 2 and raw[0] in ORIGIN:
            src.origin[raw[0]] = cells[1]
    for key in ORIGIN:
        if not src.origin.get(key):
            src.faults.append(f"{SOURCE}: no `{key}` row")
    if src.origin.get("commit") and not HEX40.match(src.origin["commit"]):
        src.faults.append(f"{SOURCE}: commit {src.origin['commit']!r} is not 40 hex digits")
    return src


def tree_files(root: str) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """Every file under skills/ with its sha256 and its mode (`x` when its
    owner may run it, else `-`), and the faults of entries that are not
    plain files."""
    found: dict[str, str] = {}
    modes: dict[str, str] = {}
    faults: list[str] = []
    for here, dirs, files in os.walk(os.path.join(root, TREE)):
        dirs.sort()
        for name in dirs:
            if os.path.islink(os.path.join(here, name)):
                faults.append(f"{os.path.relpath(os.path.join(here, name), root)}: a symlink, not a copied file")
        for name in sorted(files):
            full = os.path.join(here, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if os.path.islink(full) or not os.path.isfile(full):
                faults.append(f"{rel}: a symlink, not a copied file")
                continue
            with open(full, "rb") as f:
                found[rel] = hashlib.sha256(f.read()).hexdigest()
            modes[rel] = "x" if os.stat(full).st_mode & stat.S_IXUSR else "-"
    return found, modes, faults


def compare(listed: dict[str, str], found: dict[str, str],
            listed_modes: dict[str, str], found_modes: dict[str, str]) -> list[str]:
    faults: list[str] = []
    for path in sorted(set(listed) | set(found)):
        if path not in found:
            faults.append(f"{path}: listed in {SOURCE}, not in the tree")
        elif path not in listed:
            faults.append(f"{path}: in the tree, not listed in {SOURCE}")
        elif listed[path] != found[path]:
            faults.append(f"{path}: its bytes differ from the copy: sha256 {found[path]}, {SOURCE} says {listed[path]}")
        elif listed_modes.get(path) != found_modes.get(path):
            faults.append(f"{path}: its mode differs from the copy: {found_modes.get(path)}, "
                          f"{SOURCE} says {listed_modes.get(path)}")
    return faults


def check(root: str) -> tuple[list[str], int]:
    """The faults, and the number of files listed."""
    source = os.path.join(root, SOURCE)
    has_tree = os.path.isdir(os.path.join(root, TREE))
    if not os.path.isfile(source):
        return ([f"{SOURCE}: not here, and {TREE}/ is"] if has_tree else []), 0
    with open(source, encoding="utf-8") as f:
        src = parse(f.read())
    found, modes, faults = tree_files(root)
    if not src.files:
        faults.append(f"{SOURCE}: lists no file")
    return src.faults + faults + compare(src.files, found, src.modes, modes), len(src.files)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the repository's root (default: here)")
    a = ap.parse_args(argv)
    faults, listed = check(a.root)
    for fault in faults:
        print(fault)
    if faults:
        print(f"source: {len(faults)} faults", file=sys.stderr)
        return 1
    print(f"source: ok; {listed} files, each as {SOURCE} lists it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
