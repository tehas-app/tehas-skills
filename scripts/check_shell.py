#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""The shell part of the `types` check: shellcheck over every shell script,
with two counts that only fall.

    check_shell.py [--root DIR] [--shellcheck PROGRAM]

A shell script is a file whose name ends in `.sh`, or whose first line is
a `#!` naming sh, bash, dash or ksh, anywhere under DIR but `.git`. Each is
given to shellcheck at its default severity, and two things are counted
for each file:

- `shellcheck`: the findings shellcheck reports, its strict error count
  (std5 coding standard R12);
- `sh-escape`: the lines that switch a check off, `# shellcheck disable`.

shellcheck runs with `--norc` and an empty `SHELLCHECK_OPTS`, so neither
a `.shellcheckrc` nor the environment can switch a check off beside the
sh-escape count; and a `.shellcheckrc` or `shellcheckrc` anywhere in the
tree is a fault of its own, named.

`scripts/shellcheck.max` and `scripts/sh-escape.max` give each count's
maximum by file, one `path count` line each, `#` starting a comment. A file
they do not list has a maximum of 0, so new code is clean from its first
commit. A count above its maximum fails. A count below it fails too, and
says to lower the maximum, so a count once fallen stays down. A listed
file that is not in the tree is only noted: the maxima name the copied
scripts before they are copied.

Exit status: 0 when every count is at its maximum, 1 otherwise, 2 when
shellcheck cannot be run or a maximum file cannot be read.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass

SHELLS = ("sh", "bash", "dash", "ksh")
ESCAPE = re.compile(r"#\s*shellcheck\s+disable")
MAX_FILES = {"shellcheck": "scripts/shellcheck.max", "sh-escape": "scripts/sh-escape.max"}
RC_NAMES = (".shellcheckrc", "shellcheckrc")


class Unreadable(Exception):
    pass


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    level: str
    code: int
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: SC{self.code} ({self.level}): {self.message}"


def is_shell(path: str) -> bool:
    """Whether the file at path is a shell script, by its name or its `#!`."""
    if path.endswith(".sh"):
        return True
    try:
        with open(path, "rb") as f:
            first = f.readline(256)
    except OSError:
        return False
    if not first.startswith(b"#!"):
        return False
    words = first[2:].decode("utf-8", "replace").split()
    if not words:
        return False
    program = os.path.basename(words[0])
    if program == "env":
        rest = [w for w in words[1:] if not w.startswith("-")]
        program = rest[0] if rest else ""
    return program in SHELLS


def shell_files(root: str) -> list[str]:
    """Every shell script under root, sorted, relative with `/`."""
    found: list[str] = []
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in files:
            full = os.path.join(here, name)
            if os.path.isfile(full) and not os.path.islink(full) and is_shell(full):
                found.append(os.path.relpath(full, root).replace(os.sep, "/"))
    return sorted(found)


def rc_files(root: str) -> list[str]:
    """Every shellcheck rc file under root, sorted, relative with `/`."""
    found: list[str] = []
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in list(files) + list(dirs):
            if name in RC_NAMES:
                found.append(os.path.relpath(os.path.join(here, name), root).replace(os.sep, "/"))
    return sorted(found)


def parse_max(text: str, where: str) -> dict[str, int]:
    """The `path count` lines of a maximum file."""
    out: dict[str, int] = {}
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2 or not parts[1].isdigit():
            raise Unreadable(f"{where}:{number}: not a `path count` line: {raw.strip()}")
        if parts[0] in out:
            raise Unreadable(f"{where}:{number}: {parts[0]} is listed twice")
        out[parts[0]] = int(parts[1])
    return out


def read_max(root: str, path: str) -> dict[str, int]:
    full = os.path.join(root, path)
    if not os.path.isfile(full):
        return {}
    with open(full, encoding="utf-8") as f:
        return parse_max(f.read(), path)


def escapes(text: str) -> int:
    """The lines of a script that switch a shellcheck check off."""
    return sum(1 for line in text.split("\n") if ESCAPE.search(line))


def parse_findings(output: str) -> list[Finding]:
    """shellcheck's `-f json1` output, as findings."""
    try:
        doc = json.loads(output)
        return [Finding(str(c["file"]), int(c["line"]), str(c["level"]), int(c["code"]), str(c["message"]))
                for c in doc["comments"]]
    except (ValueError, KeyError, TypeError) as e:
        raise Unreadable(f"shellcheck: output not read: {e}") from e


def run_shellcheck(root: str, files: list[str], program: str) -> list[Finding]:
    if not files:
        return []
    try:
        done = subprocess.run([program, "--norc", "-f", "json1", "--", *files], cwd=root,
                              env={**os.environ, "SHELLCHECK_OPTS": ""},
                              capture_output=True, text=True, check=False)
    except OSError as e:
        raise Unreadable(f"shellcheck: cannot run {program}: {e}") from e
    if done.returncode not in (0, 1):
        raise Unreadable(f"shellcheck: exit {done.returncode}: {done.stderr.strip()}")
    return parse_findings(done.stdout)


def judge(name: str, counts: dict[str, int], maxima: dict[str, int],
          present: list[str]) -> tuple[list[str], list[str]]:
    """The faults and the notes of one count against its maxima."""
    faults: list[str] = []
    notes: list[str] = []
    for path in present:
        n, most = counts.get(path, 0), maxima.get(path, 0)
        if n > most:
            faults.append(f"{path}: {n} {name}, above its max {most}")
        elif n < most:
            faults.append(f"{path}: {n} {name}, below its max {most}: lower the max to {n}")
    for path in sorted(set(maxima) - set(present)):
        notes.append(f"{path}: listed in {MAX_FILES[name]}, not in the tree")
    return faults, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the repository's root (default: here)")
    ap.add_argument("--shellcheck", default="shellcheck", help="the shellcheck program to run")
    a = ap.parse_args(argv)
    try:
        maxima = {name: read_max(a.root, path) for name, path in MAX_FILES.items()}
        files = shell_files(a.root)
        found = run_shellcheck(a.root, files, a.shellcheck)
    except Unreadable as e:
        print(f"shell: {e}", file=sys.stderr)
        return 2
    counts: dict[str, dict[str, int]] = {"shellcheck": {}, "sh-escape": {}}
    for finding in found:
        counts["shellcheck"][finding.path] = counts["shellcheck"].get(finding.path, 0) + 1
    for path in files:
        with open(os.path.join(a.root, path), encoding="utf-8", errors="replace") as f:
            counts["sh-escape"][path] = escapes(f.read())
    faults = [f"{rc}: a shellcheck rc file; checks are switched off only by a counted "
              "`# shellcheck disable` line" for rc in rc_files(a.root)]
    for name in MAX_FILES:
        bad, notes = judge(name, counts[name], maxima[name], files)
        faults.extend(bad)
        for note in notes:
            print(f"note: {note}")
    for finding in found:
        if counts["shellcheck"].get(finding.path, 0) > maxima["shellcheck"].get(finding.path, 0):
            print(finding)
    for fault in faults:
        print(fault)
    total = {name: sum(c.values()) for name, c in counts.items()}
    summary = (f"{len(files)} shell scripts, {total['shellcheck']} shellcheck findings, "
               f"{total['sh-escape']} sh-escape")
    if faults:
        print(f"shell: {len(faults)} faults; {summary}", file=sys.stderr)
        return 1
    print(f"shell: ok; {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
