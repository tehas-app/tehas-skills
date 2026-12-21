#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""Tests of check_docs.py. Run: python3 -m unittest discover -s scripts -p '*_test.py'"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_docs  # noqa: E402

SKILL_HEAD = "---\nname: one\ndescription: Use when testing.\n---\n\n# One\n"


class Tree:
    """A scratch repository, removed at the end of the test."""

    def __init__(self, test: unittest.TestCase) -> None:
        self._dir = tempfile.TemporaryDirectory()
        test.addCleanup(self._dir.cleanup)
        self.root = self._dir.name

    def write(self, path: str, text: str = "") -> None:
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def faults(self) -> list[str]:
        found, _ = check_docs.check(self.root)
        return [str(f) for f in found]


class Links(unittest.TestCase):
    def test_an_empty_tree_is_clean(self) -> None:
        tree = Tree(self)
        self.assertEqual(tree.faults(), [])

    def test_a_link_to_a_missing_file_is_named_with_its_line(self) -> None:
        tree = Tree(self)
        tree.write("README.md", "# Top\n\nSee [the guide](docs/guide.md).\n")
        self.assertEqual(tree.faults(), ["README.md:3: links to docs/guide.md, which is not here"])

    def test_a_link_to_a_file_that_is_here_passes(self) -> None:
        tree = Tree(self)
        tree.write("docs/guide.md", "# Guide\n\nBack to [the top](../README.md#top).\n")
        tree.write("README.md", "See [the guide](docs/guide.md) and [licence](LICENSE).\n")
        tree.write("LICENSE", "text")
        self.assertEqual(tree.faults(), [])

    def test_a_link_to_a_folder_with_a_slash_needs_a_folder(self) -> None:
        tree = Tree(self)
        tree.write("README.md", "[skills](skills/) and [notes](notes/)\n")
        tree.write("skills/x.txt", "")
        tree.write("notes", "a file, not a folder")
        self.assertEqual(tree.faults(), ["README.md:1: links to notes/, which is not here"])

    def test_links_with_a_scheme_or_to_an_anchor_are_left_alone(self) -> None:
        tree = Tree(self)
        tree.write("README.md", "[a](https://example.org/x.md) [b](mailto:a@b.c) [c](#part)\n")
        self.assertEqual(tree.faults(), [])

    def test_a_root_link_is_read_from_the_root(self) -> None:
        tree = Tree(self)
        tree.write("LICENSE", "")
        tree.write("docs/a.md", "[licence](/LICENSE) [gone](/NOTICE)\n")
        self.assertEqual(tree.faults(), ["docs/a.md:1: links to /NOTICE, which is not here"])

    def test_a_link_that_leaves_the_repository_is_a_fault(self) -> None:
        tree = Tree(self)
        tree.write("outside.md", "")
        root = os.path.join(tree.root, "repo")
        tree.write("repo/README.md", "[a](../outside.md) [b](/../outside.md) [c](docs/../README.md)\n")
        found, _ = check_docs.check(root)
        self.assertEqual([str(f) for f in found], [
            "README.md:1: links to ../outside.md, which leaves the repository",
            "README.md:1: links to /../outside.md, which leaves the repository"])

    def test_images_reference_definitions_and_escaped_names_are_links(self) -> None:
        tree = Tree(self)
        tree.write("a b.md", "")
        tree.write("README.md", "![pic](pic.png)\n[x](a%20b.md)\n\n[ref]: gone.md\n")
        self.assertEqual(tree.faults(), [
            "README.md:1: links to pic.png, which is not here",
            "README.md:4: links to gone.md, which is not here",
        ])

    def test_code_is_no_link(self) -> None:
        tree = Tree(self)
        tree.write("README.md", "`[a](gone.md)`\n\n```\n[b](gone.md)\n```\n\n~~~~\n[c](gone.md)\n~~~~\n")
        self.assertEqual(tree.faults(), [])

    def test_the_git_folder_is_not_read(self) -> None:
        tree = Tree(self)
        tree.write(".git/x.md", "[a](gone.md)\n")
        self.assertEqual(tree.faults(), [])


class Skills(unittest.TestCase):
    def test_a_skill_with_its_front_matter_passes(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", SKILL_HEAD)
        found, tally = check_docs.check(tree.root)
        self.assertEqual(found, [])
        self.assertEqual(tally.skills, 1)

    def test_a_skill_with_no_front_matter_fails(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "# One\n")
        self.assertEqual(tree.faults(), [
            "skills/one/SKILL.md:1: no front matter: a SKILL.md opens with ---, its keys, and ---"])

    def test_an_unclosed_front_matter_fails(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "---\nname: one\ndescription: d\n")
        self.assertEqual(len(tree.faults()), 1)

    def test_a_missing_or_empty_key_fails(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "---\nname: one\n---\n")
        tree.write("skills/two/SKILL.md", "---\nname:\ndescription: d\n---\n")
        self.assertEqual(tree.faults(), [
            "skills/one/SKILL.md:1: front matter: no `description`, or it has no value",
            "skills/two/SKILL.md:1: front matter: no `name`, or it has no value",
        ])

    def test_a_folded_value_counts(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/SKILL.md", "---\nname: one\ndescription: >\n  Use when folded.\n---\n")
        self.assertEqual(tree.faults(), [])

    def test_a_named_file_beside_the_skill_must_be_there(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/references/setup.md", "")
        tree.write("skills/one/SKILL.md", SKILL_HEAD + "Read `references/setup.md`, then `references/gone.md`.\n")
        self.assertEqual(tree.faults(), ["skills/one/SKILL.md:7: names `references/gone.md`, which is not here"])

    def test_a_named_file_in_a_sister_skill_must_be_there(self) -> None:
        tree = Tree(self)
        tree.write("skills/two/SKILL.md", SKILL_HEAD)
        tree.write("skills/one/SKILL.md", SKILL_HEAD + "`../two/SKILL.md` `../three/SKILL.md` `../two/scripts/`\n")
        self.assertEqual(tree.faults(), [
            "skills/one/SKILL.md:7: names `../three/SKILL.md`, which is not here",
            "skills/one/SKILL.md:7: names `../two/scripts/`, which is not here",
        ])

    def test_paths_of_other_trees_and_placeholders_are_not_named_files(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/references/a.md", "")
        tree.write("skills/one/SKILL.md", SKILL_HEAD + "`crates/x/y.rs` `.github/` `/etc` `~/.ssh` "
                   "`references/<name>.md` `references/*.md` `a b/c` `tmp/`\n")
        self.assertEqual(tree.faults(), [])

    def test_a_named_file_that_leaves_the_repository_is_a_fault(self) -> None:
        tree = Tree(self)
        tree.write("outside/SKILL.md", "")
        root = os.path.join(tree.root, "repo")
        tree.write("repo/skills/one/SKILL.md", SKILL_HEAD + "`../../../outside/SKILL.md`\n")
        found, _ = check_docs.check(root)
        self.assertEqual([str(f) for f in found], [
            "skills/one/SKILL.md:7: names `../../../outside/SKILL.md`, which leaves the repository"])

    def test_the_front_matter_names_no_file(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/references/a.md", "")
        tree.write("skills/one/SKILL.md", "---\nname: one\ndescription: Read `references/gone.md` first.\n---\n"
                   "\n`references/a.md`\n")
        found, tally = check_docs.check(tree.root)
        self.assertEqual([str(f) for f in found], [])
        self.assertEqual(tally.named, 1)

    def test_a_named_file_in_a_code_block_is_not_checked(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/references/a.md", "")
        tree.write("skills/one/SKILL.md", SKILL_HEAD + "```\n`references/gone.md`\n```\n")
        self.assertEqual(tree.faults(), [])

    def test_only_a_skill_file_has_its_named_files_checked(self) -> None:
        tree = Tree(self)
        tree.write("skills/one/references/a.md", "`b/gone.md`\n")
        tree.write("skills/one/references/b/c.md", "")
        self.assertEqual(tree.faults(), [])


class Main(unittest.TestCase):
    def run_main(self, args: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_docs.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_clean_exits_0(self) -> None:
        tree = Tree(self)
        tree.write("README.md", "# Top\n")
        code, out, _ = self.run_main(["--root", tree.root])
        self.assertEqual(code, 0)
        self.assertIn("docs: ok", out)

    def test_a_fault_exits_1_and_names_it(self) -> None:
        tree = Tree(self)
        tree.write("README.md", "[x](gone.md)\n")
        code, out, err = self.run_main(["--root", tree.root])
        self.assertEqual(code, 1)
        self.assertIn("README.md:1: links to gone.md", out)
        self.assertIn("1 faults", err)

    def test_no_folder_exits_2(self) -> None:
        tree = Tree(self)
        code, _, err = self.run_main(["--root", os.path.join(tree.root, "none")])
        self.assertEqual(code, 2)
        self.assertIn("no such folder", err)


if __name__ == "__main__":
    unittest.main()
