#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""Tests of check_shell.py. Run: python3 -m unittest discover -s scripts -p '*_test.py'"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_shell  # noqa: E402

FAKE = """#!{python}
import sys
with open({answer!r}) as f:
    sys.stdout.write(f.read())
sys.exit({code})
"""


class Tree:
    """A scratch repository and a stand-in shellcheck, removed at the end."""

    def __init__(self, test: unittest.TestCase) -> None:
        self._dir = tempfile.TemporaryDirectory()
        test.addCleanup(self._dir.cleanup)
        self.root = os.path.join(self._dir.name, "repo")
        os.makedirs(self.root)
        self.fake = os.path.join(self._dir.name, "fake-shellcheck")

    def write(self, path: str, text: str = "") -> None:
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def shellcheck_says(self, comments: list[dict[str, object]], code: int = 1, raw: str | None = None) -> str:
        answer = os.path.join(os.path.dirname(self.fake), "answer.json")
        with open(answer, "w", encoding="utf-8") as f:
            f.write(raw if raw is not None else json.dumps({"comments": comments}))
        with open(self.fake, "w", encoding="utf-8") as f:
            f.write(FAKE.format(python=sys.executable, answer=answer, code=code))
        os.chmod(self.fake, os.stat(self.fake).st_mode | stat.S_IXUSR)
        return self.fake

    def run(self, program: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_shell.main(["--root", self.root, "--shellcheck", program])
        return code, out.getvalue(), err.getvalue()


RECORDER = """#!{python}
import json, os, sys
with open({record!r}, "w") as f:
    json.dump({{"argv": sys.argv[1:], "opts": os.environ.get("SHELLCHECK_OPTS")}}, f)
sys.stdout.write('{{"comments": []}}')
"""


def comment(path: str, line: int = 1, code: int = 2034) -> dict[str, object]:
    return {"file": path, "line": line, "column": 1, "level": "warning", "code": code, "message": "m"}


class Files(unittest.TestCase):
    def test_shell_is_known_by_name_or_by_its_first_line(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo a\n")
        tree.write("skills/x/scripts/run", "#!/usr/bin/env bash\necho\n")
        tree.write("skills/x/scripts/plain", "#!/bin/sh\necho\n")
        tree.write("skills/x/scripts/flagged", "#!/usr/bin/env -S bash -e\necho\n")
        tree.write("scripts/tool.py", "#!/usr/bin/env python3\n")
        tree.write("notes.txt", "echo\n")
        tree.write(".git/hooks/pre-commit.sh", "echo\n")
        self.assertEqual(check_shell.shell_files(tree.root), [
            "a.sh", "skills/x/scripts/flagged", "skills/x/scripts/plain", "skills/x/scripts/run"])

    def test_escapes_are_counted_by_line(self) -> None:
        self.assertEqual(check_shell.escapes("a\n# shellcheck disable=SC1090\n  #shellcheck  disable=SC1\nb # shellcheck source=x\n"), 2)

    def test_a_max_file_is_read_and_a_bad_line_refused(self) -> None:
        self.assertEqual(check_shell.parse_max("# why\n\na/b 3  # copied\nc 0\n", "m"), {"a/b": 3, "c": 0})
        with self.assertRaisesRegex(check_shell.Unreadable, "m:1: not a `path count` line"):
            check_shell.parse_max("a/b three\n", "m")
        with self.assertRaisesRegex(check_shell.Unreadable, "listed twice"):
            check_shell.parse_max("a 1\na 2\n", "m")


class Judge(unittest.TestCase):
    def test_an_unlisted_file_has_max_0(self) -> None:
        faults, _ = check_shell.judge("sh-escape", {"new.sh": 1}, {}, ["new.sh"])
        self.assertEqual(faults, ["new.sh: 1 sh-escape, above its max 0"])

    def test_a_count_at_its_max_passes(self) -> None:
        self.assertEqual(check_shell.judge("sh-escape", {"old": 3}, {"old": 3}, ["old"]), ([], []))

    def test_a_count_below_its_max_asks_to_lower_it(self) -> None:
        faults, _ = check_shell.judge("shellcheck", {"old": 1}, {"old": 3}, ["old"])
        self.assertEqual(faults, ["old: 1 shellcheck, below its max 3: lower the max to 1"])

    def test_a_listed_file_not_in_the_tree_is_a_note(self) -> None:
        faults, notes = check_shell.judge("shellcheck", {}, {"later": 4}, [])
        self.assertEqual(faults, [])
        self.assertEqual(notes, ["later: listed in scripts/shellcheck.max, not in the tree"])


class Main(unittest.TestCase):
    def test_a_clean_tree_passes(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo a\n")
        code, out, _ = tree.run(tree.shellcheck_says([], code=0))
        self.assertEqual(code, 0)
        self.assertIn("shell: ok; 1 shell scripts, 0 shellcheck findings, 0 sh-escape", out)

    def test_a_finding_in_new_code_fails_and_is_shown(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "x=1\n")
        code, out, _ = tree.run(tree.shellcheck_says([comment("a.sh")]))
        self.assertEqual(code, 1)
        self.assertIn("a.sh:1: SC2034 (warning): m", out)
        self.assertIn("a.sh: 1 shellcheck, above its max 0", out)

    def test_counts_at_their_maxima_pass(self) -> None:
        tree = Tree(self)
        tree.write("old.sh", "# shellcheck disable=SC1090\n. \"$f\"\n")
        tree.write("scripts/shellcheck.max", "old.sh 2\n")
        tree.write("scripts/sh-escape.max", "old.sh 1\nnot-yet.sh 3\n")
        code, out, _ = tree.run(tree.shellcheck_says([comment("old.sh"), comment("old.sh", 2)]))
        self.assertEqual(code, 0, out)
        self.assertIn("note: not-yet.sh: listed in scripts/sh-escape.max, not in the tree", out)

    def test_a_new_escape_fails(self) -> None:
        tree = Tree(self)
        tree.write("new.sh", "# shellcheck disable=SC2034\nx=1\n")
        code, out, _ = tree.run(tree.shellcheck_says([], code=0))
        self.assertEqual(code, 1)
        self.assertIn("new.sh: 1 sh-escape, above its max 0", out)

    def test_shellcheck_runs_with_no_rc_and_no_opts(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo\n")
        record = os.path.join(os.path.dirname(tree.fake), "record.json")
        with open(tree.fake, "w", encoding="utf-8") as f:
            f.write(RECORDER.format(python=sys.executable, record=record))
        os.chmod(tree.fake, 0o755)
        with unittest.mock.patch.dict(os.environ, {"SHELLCHECK_OPTS": "--exclude=SC2034"}):
            code, out, _ = tree.run(tree.fake)
        self.assertEqual(code, 0, out)
        with open(record, encoding="utf-8") as f:
            seen = json.load(f)
        self.assertEqual(seen["argv"][:1], ["--norc"])
        self.assertEqual(seen["opts"], "")

    def test_a_shellcheckrc_in_the_tree_is_a_fault(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo\n")
        tree.write(".shellcheckrc", "disable=all\n")
        tree.write("skills/x/shellcheckrc", "disable=SC2034\n")
        tree.write(".git/.shellcheckrc", "")
        code, out, _ = tree.run(tree.shellcheck_says([], code=0))
        self.assertEqual(code, 1)
        self.assertIn(".shellcheckrc: a shellcheck rc file", out)
        self.assertIn("skills/x/shellcheckrc: a shellcheck rc file", out)
        self.assertNotIn(".git/", out)

    def test_shellcheck_that_cannot_run_exits_2(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo\n")
        code, _, err = tree.run(os.path.join(tree.root, "no-such-shellcheck"))
        self.assertEqual(code, 2)
        self.assertIn("cannot run", err)

    def test_shellcheck_failing_outright_exits_2(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo\n")
        code, _, err = tree.run(tree.shellcheck_says([], code=3))
        self.assertEqual(code, 2)
        self.assertIn("exit 3", err)

    def test_output_not_read_exits_2(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "echo\n")
        code, _, err = tree.run(tree.shellcheck_says([], raw="not json"))
        self.assertEqual(code, 2)
        self.assertIn("output not read", err)

    def test_a_bad_max_file_exits_2(self) -> None:
        tree = Tree(self)
        tree.write("scripts/sh-escape.max", "a.sh many\n")
        code, _, err = tree.run(tree.shellcheck_says([], code=0))
        self.assertEqual(code, 2)
        self.assertIn("scripts/sh-escape.max:1", err)


@unittest.skipUnless(shutil.which("shellcheck"), "shellcheck is not installed here; CI installs it")
class RealShellcheck(unittest.TestCase):
    def test_the_real_shellcheck_is_read(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "#!/bin/sh\nunused=1\n")
        tree.write("b.sh", "#!/bin/sh\necho ok\n")
        found = check_shell.run_shellcheck(tree.root, ["a.sh", "b.sh"], "shellcheck")
        self.assertEqual([(f.path, f.code) for f in found], [("a.sh", 2034)])

    def test_an_rc_above_the_tree_and_the_environment_switch_nothing_off(self) -> None:
        tree = Tree(self)
        tree.write("a.sh", "#!/bin/sh\nunused=1\n")
        with open(os.path.join(os.path.dirname(tree.root), ".shellcheckrc"), "w", encoding="utf-8") as f:
            f.write("disable=SC2034\n")
        with unittest.mock.patch.dict(os.environ, {"SHELLCHECK_OPTS": "--exclude=SC2034"}):
            found = check_shell.run_shellcheck(tree.root, ["a.sh"], "shellcheck")
        self.assertEqual([(f.path, f.code) for f in found], [("a.sh", 2034)])


if __name__ == "__main__":
    unittest.main()
