#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""Tests of check_source.py. Run: python3 -m unittest discover -s scripts -p '*_test.py'"""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_source  # noqa: E402

COMMIT = "4c3e3a523edc58bce4581e4124224dbb87dfa513"
HEAD = (
    "# Where skills/ came from\n\n"
    "| What | Value |\n| --- | --- |\n"
    "| repository | `tehas-app/tehas-industry` |\n"
    "| tag | `v2.2.0-beta.4` |\n"
    f"| commit | `{COMMIT}` |\n\n"
    "## Files\n\n| Path | mode | sha256 |\n| --- | --- | --- |\n"
)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Tree:
    """A scratch repository, removed at the end of the test."""

    def __init__(self, test: unittest.TestCase) -> None:
        self._dir = tempfile.TemporaryDirectory()
        test.addCleanup(self._dir.cleanup)
        self.root = self._dir.name

    def write(self, path: str, text: str = "") -> None:
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full) or self.root, exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def source(self, rows: dict[str, str], head: str = HEAD, run: tuple[str, ...] = ()) -> None:
        body = "".join(f"| `{path}` | `{'x' if path in run else '-'}` | `{digest}` |\n"
                       for path, digest in rows.items())
        self.write("SOURCE.md", head + body)

    def faults(self) -> list[str]:
        found, _ = check_source.check(self.root)
        return found


class Copy(unittest.TestCase):
    def test_no_source_and_no_tree_passes(self) -> None:
        self.assertEqual(Tree(self).faults(), [])

    def test_a_tree_as_listed_passes(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "one\n")
        tree.write("skills/one/scripts/run", "#!/bin/sh\n")
        tree.source({"skills/one/SKILL.md": sha("one\n"), "skills/one/scripts/run": sha("#!/bin/sh\n")})
        found, listed = check_source.check(tree.root)
        self.assertEqual((found, listed), ([], 2))

    def test_a_changed_byte_is_named(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "one!\n")
        tree.source({"skills/one/SKILL.md": sha("one\n")})
        now, was = sha("one!\n"), sha("one\n")
        self.assertEqual(tree.faults(), [
            f"skills/one/SKILL.md: its bytes differ from the copy: sha256 {now}, SOURCE.md says {was}"])

    def test_an_executable_bit_not_as_listed_is_named(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/scripts/run", "#!/bin/sh\n")
        tree.write("skills/one/SKILL.md", "one\n")
        run = os.path.join(tree.root, "skills/one/scripts/run")
        rows = {"skills/one/SKILL.md": sha("one\n"), "skills/one/scripts/run": sha("#!/bin/sh\n")}
        tree.source(rows, run=("skills/one/scripts/run",))
        self.assertEqual(tree.faults(), ["skills/one/scripts/run: its mode differs from the copy: -, SOURCE.md says x"])
        os.chmod(run, 0o755)
        self.assertEqual(tree.faults(), [])
        tree.source(rows)
        self.assertEqual(tree.faults(), ["skills/one/scripts/run: its mode differs from the copy: x, SOURCE.md says -"])

    def test_a_file_not_listed_is_named(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "one\n")
        tree.write("skills/one/extra.md", "x\n")
        tree.source({"skills/one/SKILL.md": sha("one\n")})
        self.assertEqual(tree.faults(), ["skills/one/extra.md: in the tree, not listed in SOURCE.md"])

    def test_a_listed_file_not_in_the_tree_is_named(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "one\n")
        tree.source({"skills/one/SKILL.md": sha("one\n"), "skills/one/gone.md": sha("x")})
        self.assertEqual(tree.faults(), ["skills/one/gone.md: listed in SOURCE.md, not in the tree"])

    def test_a_tree_without_source_fails(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "one\n")
        self.assertEqual(tree.faults(), ["SOURCE.md: not here, and skills/ is"])

    def test_a_source_that_lists_no_file_fails(self) -> None:
        tree = Tree(self)
        tree.source({})
        self.assertEqual(tree.faults(), ["SOURCE.md: lists no file"])

    @unittest.skipUnless(hasattr(os, "symlink"), "no symlinks here")
    def test_a_symlink_is_no_copied_file(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "one\n")
        os.symlink("SKILL.md", os.path.join(tree.root, "skills/one/link.md"))
        tree.source({"skills/one/SKILL.md": sha("one\n")})
        self.assertEqual(tree.faults(), ["skills/one/link.md: a symlink, not a copied file"])


class Rows(unittest.TestCase):
    def test_a_missing_origin_row_and_a_short_commit_are_named(self) -> None:
        head = HEAD.replace("| tag | `v2.2.0-beta.4` |\n", "").replace(COMMIT, "4c3e3a5")
        src = check_source.parse(head + f"| `skills/a.md` | `-` | `{sha('a')}` |\n")
        self.assertEqual(src.faults, ["SOURCE.md: no `tag` row",
                                      "SOURCE.md: commit '4c3e3a5' is not 40 hex digits"])
        self.assertEqual(src.origin["repository"], "tehas-app/tehas-industry")

    def test_a_bad_sha256_a_double_and_a_path_outside_are_named(self) -> None:
        good = sha("a")
        text = HEAD + (f"| `skills/a.md` | `-` | `{good}` |\n"
                       "| `skills/b.md` | `-` | `abc` |\n"
                       f"| `skills/a.md` | `-` | `{good}` |\n"
                       f"| `skills/../x.md` | `-` | `{good}` |\n")
        src = check_source.parse(text)
        lines = len(HEAD.split("\n"))
        self.assertEqual(src.faults, [
            f"SOURCE.md:{lines + 1}: skills/b.md: 'abc' is no sha256",
            f"SOURCE.md:{lines + 2}: skills/a.md: listed twice",
            f"SOURCE.md:{lines + 3}: skills/../x.md: not a file under skills/"])
        self.assertEqual(src.files, {"skills/a.md": good})

    def test_a_bad_mode_and_a_row_without_one_are_named(self) -> None:
        good = sha("a")
        text = HEAD + (f"| `skills/a.md` | `-` | `{good}` |\n"
                       f"| `skills/b.md` | `{good}` |\n"
                       f"| `skills/c.md` | `755` | `{good}` |\n")
        src = check_source.parse(text)
        lines = len(HEAD.split("\n"))
        self.assertEqual(src.faults, [
            f"SOURCE.md:{lines + 1}: skills/b.md: not a row of path, mode and sha256",
            f"SOURCE.md:{lines + 2}: skills/c.md: mode '755' is not x or -"])
        self.assertEqual(src.modes, {"skills/a.md": "-"})


class Main(unittest.TestCase):
    def run_main(self, root: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_source.main(["--root", root])
        return code, out.getvalue()

    def test_exit_0_when_the_tree_is_the_copy(self) -> None:
        tree = Tree(self)
        tree.write("skills/a.md", "a")
        tree.source({"skills/a.md": sha("a")})
        self.assertEqual(self.run_main(tree.root), (0, "source: ok; 1 files, each as SOURCE.md lists it\n"))

    def test_exit_1_and_each_fault_printed_when_not(self) -> None:
        tree = Tree(self)
        tree.write("skills/a.md", "b")
        tree.source({"skills/a.md": sha("a")})
        code, out = self.run_main(tree.root)
        self.assertEqual(code, 1)
        self.assertIn("skills/a.md: its bytes differ from the copy", out)

    def test_this_repository_is_the_copy_it_names(self) -> None:
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertEqual(check_source.check(here)[0], [])


if __name__ == "__main__":
    unittest.main()
