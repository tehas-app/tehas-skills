#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""The `docs` check: the markdown of this repository points only at files
that are here.

    check_docs.py [--root DIR]

It reads every `.md` file under DIR (default: the current directory),
leaving out `.git`, and fails, naming each fault as `path:line: what`, when:

1. a relative link, `[text](target)`, `![alt](target)` or a reference
   definition `[label]: target`, names a file or folder that is not
   there. A link with a scheme (`https:`, `mailto:`) or to an anchor of
   the same page (`#part`) is not a file and is left alone. A target that
   starts with `/` is read from DIR, as GitHub reads it. A link that
   leaves DIR (`../../elsewhere.md`) is a fault, even when the file is
   there. Text in code spans and fenced code blocks is no link.
2. a `SKILL.md` does not open with a front matter (a `---` line, then
   `key: value` lines, then a `---` line) that gives `name` and
   `description`, each with a value.
3. a `SKILL.md` names a file in a code span that is not there. A code
   span names a file when its text is a relative path with a `/` in it and
   no blanks, wildcards or `<placeholders>`, and either it starts with
   `../` or its first folder is a folder beside the `SKILL.md`. So
   `references/setup.md` and `../millwright/SKILL.md` are checked, and a
   path into another repository (`crates/...`, `.github/`) is not. A
   named file that leaves DIR is a fault. The front matter is no prose:
   its code spans name no file.

Exit status: 0 when nothing is wrong, 1 with faults, 2 when DIR is no
folder.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import urllib.parse
from dataclasses import dataclass

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)(.+?)\1")
INLINE_LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*(<[^>]*>|[^\s)]+)(?:\s+[^)]*)?\)")
REFERENCE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
FRONT_KEY = re.compile(r"^([A-Za-z0-9_-]+):(.*)$")
NAMED_PATH = re.compile(r"^(?:\.\./)*[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?$")
REQUIRED_KEYS = ("name", "description")


@dataclass(frozen=True)
class Fault:
    path: str
    line: int
    what: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.what}"


@dataclass
class Tally:
    files: int = 0
    links: int = 0
    skills: int = 0
    named: int = 0


def markdown_files(root: str) -> list[str]:
    """Every `.md` file under root, as a sorted list of paths relative to
    root with `/` between folders, leaving out `.git`."""
    found: list[str] = []
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in files:
            if name.endswith(".md"):
                rel = os.path.relpath(os.path.join(here, name), root)
                found.append(rel.replace(os.sep, "/"))
    return sorted(found)


def prose_lines(text: str) -> list[tuple[int, str]]:
    """The lines outside fenced code blocks, numbered from 1."""
    out: list[tuple[int, str]] = []
    fence: str | None = None
    for number, line in enumerate(text.split("\n"), start=1):
        m = FENCE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                continue
            out.append((number, line))
        elif m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                and line.strip() == m.group(1):
            fence = None
    return out


def code_spans(line: str) -> list[str]:
    return [m.group(2).strip() for m in CODE_SPAN.finditer(line)]


def without_code_spans(line: str) -> str:
    return CODE_SPAN.sub("", line)


def link_targets(line: str) -> list[str]:
    """The targets of the links on one line of prose."""
    plain = without_code_spans(line)
    targets = [m.group(1) for m in INLINE_LINK.finditer(plain)]
    ref = REFERENCE.match(plain)
    if ref:
        targets.append(ref.group(1))
    return [t[1:-1] if t.startswith("<") and t.endswith(">") else t for t in targets]


def link_file(target: str) -> str | None:
    """The file part of a link target, or None when it names no file."""
    if not target or target.startswith("#") or SCHEME.match(target):
        return None
    path = target.split("#", 1)[0].split("?", 1)[0]
    return urllib.parse.unquote(path) or None


def resolve(root: str, page: str, path: str) -> str | None:
    """Where a path written in the page at `page` points, on disk, or None
    when it leaves root."""
    top = os.path.normpath(os.path.abspath(root))
    if path.startswith("/"):
        where = os.path.normpath(os.path.join(top, path.lstrip("/")))
    else:
        where = os.path.normpath(os.path.join(top, os.path.dirname(page), path))
    return where if os.path.commonpath([top, where]) == top else None


def exists(where: str, path: str) -> bool:
    return os.path.isdir(where) if path.endswith("/") else os.path.exists(where)


def front_matter(text: str) -> tuple[dict[str, str], int] | None:
    """The top-level keys of a front matter and the line of its end, or
    None when the text opens with none. A key's value is what follows its
    colon, or its indented lines below it."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        return None
    keys: dict[str, str] = {}
    last: str | None = None
    for number, line in enumerate(lines[1:], start=2):
        if line.rstrip() == "---":
            return keys, number
        m = FRONT_KEY.match(line)
        if m:
            last = m.group(1)
            keys[last] = m.group(2).strip()
        elif last is not None and line[:1] in (" ", "\t") and line.strip():
            keys[last] = (keys[last] + " " + line.strip()).strip()
    return None


def named_file(span: str, skill_dir: str) -> bool:
    """Whether a code span in a SKILL.md names a file of this tree."""
    if "/" not in span or not NAMED_PATH.match(span) or span.startswith("/"):
        return False
    if span.startswith("../"):
        return True
    return os.path.isdir(os.path.join(skill_dir, span.split("/", 1)[0]))


def check_skill(root: str, page: str, text: str, tally: Tally) -> list[Fault]:
    faults: list[Fault] = []
    tally.skills += 1
    found = front_matter(text)
    if found is None:
        return [Fault(page, 1, "no front matter: a SKILL.md opens with ---, its keys, and ---")]
    keys, end = found
    for key in REQUIRED_KEYS:
        if not keys.get(key):
            faults.append(Fault(page, 1, f"front matter: no `{key}`, or it has no value"))
    skill_dir = os.path.join(root, os.path.dirname(page))
    for number, line in prose_lines(text):
        if number <= end:
            continue
        for span in code_spans(line):
            if named_file(span, skill_dir):
                tally.named += 1
                where = resolve(root, page, span)
                if where is None:
                    faults.append(Fault(page, number, f"names `{span}`, which leaves the repository"))
                elif not exists(where, span):
                    faults.append(Fault(page, number, f"names `{span}`, which is not here"))
    return faults


def check_page(root: str, page: str, tally: Tally) -> list[Fault]:
    with open(os.path.join(root, page), encoding="utf-8") as f:
        text = f.read()
    tally.files += 1
    faults: list[Fault] = []
    for number, line in prose_lines(text):
        for target in link_targets(line):
            path = link_file(target)
            if path is None:
                continue
            tally.links += 1
            where = resolve(root, page, path)
            if where is None:
                faults.append(Fault(page, number, f"links to {target}, which leaves the repository"))
            elif not exists(where, path):
                faults.append(Fault(page, number, f"links to {target}, which is not here"))
    if os.path.basename(page) == "SKILL.md":
        faults.extend(check_skill(root, page, text, tally))
    return faults


def check(root: str) -> tuple[list[Fault], Tally]:
    tally = Tally()
    faults: list[Fault] = []
    for page in markdown_files(root):
        faults.extend(check_page(root, page, tally))
    return faults, tally


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the repository's root (default: here)")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.root):
        print(f"docs: {a.root}: no such folder", file=sys.stderr)
        return 2
    faults, tally = check(a.root)
    for fault in faults:
        print(fault)
    summary = (f"{tally.files} markdown files, {tally.links} relative links, "
               f"{tally.skills} SKILL.md files, {tally.named} files named in them")
    if faults:
        print(f"docs: {len(faults)} faults; read {summary}", file=sys.stderr)
        return 1
    print(f"docs: ok; read {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
