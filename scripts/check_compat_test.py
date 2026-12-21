#!/usr/bin/env python3
# Copyright 2026 Jani Tarvainen
# SPDX-License-Identifier: Apache-2.0
"""Tests of check_compat.py. Run: python3 -m unittest discover -s scripts -p '*_test.py'"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_compat  # noqa: E402

COMMIT = "4c3e3a523edc58bce4581e4124224dbb87dfa513"
SOURCE_MD = (
    "| What | Value |\n| --- | --- |\n"
    "| repository | `tehas-app/tehas-industry` |\n"
    "| tag | `v2.2.0-beta.4` |\n"
    f"| commit | `{COMMIT}` |\n"
)
SOURCE = f'''schema = 1

[source]
repo = "tehas-app/tehas-industry"
tag = "v2.2.0-beta.4"
commit = "{COMMIT}"
'''
INDUSTRY = '''
[[core]]
repo = "tehas-app/tehas-industry"
works = ">=2.2.0-beta.4, <2.3.0"
tested = ["v2.2.0-beta.4"]
needs = ["industry-millwright", "industry-mcp"]
'''
FACTORY_FIXTURES = '''
[[core]]
repo = "tehas-app/tehas-factory"
tested = []
tested-by = "fixtures"
fixtures = ["v2.2.0-beta.3"]
reach = ["mcp"]
'''


def core(works: str | None = ">=2.2.0-beta.4, <2.3.0", tested: str = '["v2.2.0-beta.4"]', extra: str = "") -> str:
    claim = "" if works is None else f'works = "{works}"\n'
    return f'\n[[core]]\nrepo = "o/r"\n{claim}tested = {tested}\n{extra}'


class Tree:
    """A scratch repository, removed at the end of the test."""

    def __init__(self, test: unittest.TestCase, manifest: str | None, source_md: str | None = SOURCE_MD) -> None:
        self._dir = tempfile.TemporaryDirectory()
        test.addCleanup(self._dir.cleanup)
        self.root = self._dir.name
        if manifest is not None:
            self.write("compat.toml", manifest)
        if source_md is not None:
            self.write("SOURCE.md", source_md)

    def write(self, path: str, text: str) -> None:
        with open(os.path.join(self.root, path), "w", encoding="utf-8") as f:
            f.write(text)

    def faults(self) -> list[str]:
        return check_compat.check(self.root)


class Manifest(unittest.TestCase):
    def test_no_manifest_passes_when_nothing_is_copied(self) -> None:
        self.assertEqual(Tree(self, None, source_md=None).faults(), [])

    def test_no_manifest_beside_a_copy_is_named(self) -> None:
        self.assertEqual(Tree(self, None).faults(), ["compat.toml: not here, and SOURCE.md is"])
        tree = Tree(self, None, source_md=None)
        os.makedirs(os.path.join(tree.root, "skills"))
        self.assertEqual(tree.faults(), ["compat.toml: not here, and skills/ is"])
        tree.write("SOURCE.md", SOURCE_MD)
        self.assertEqual(tree.faults(), ["compat.toml: not here, and skills/ and SOURCE.md are"])

    def test_the_plans_form_passes(self) -> None:
        self.assertEqual(Tree(self, SOURCE + INDUSTRY + FACTORY_FIXTURES).faults(), [])

    def test_this_repositorys_manifest_keeps_the_rules(self) -> None:
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertEqual(check_compat.check(here), [])

    def test_not_toml_is_named(self) -> None:
        faults = Tree(self, "schema = = 1\n").faults()
        self.assertEqual(len(faults), 1)
        self.assertTrue(faults[0].startswith("compat.toml: not TOML: "), faults)

    def test_schema_source_and_cores_are_needed(self) -> None:
        self.assertEqual(Tree(self, "schema = 2\n").faults(), [
            "compat.toml: schema is 2, not 1",
            "compat.toml: no [source] table",
            "compat.toml: no [[core]] table"])

    def test_source_must_match_source_md(self) -> None:
        manifest = SOURCE.replace('tag = "v2.2.0-beta.4"', 'tag = "v2.2.0-beta.3"') + INDUSTRY
        self.assertEqual(Tree(self, manifest).faults(), [
            "compat.toml: source tag 'v2.2.0-beta.3', SOURCE.md says 'v2.2.0-beta.4'"])

    def test_a_short_commit_is_named(self) -> None:
        manifest = SOURCE.replace(COMMIT, "4c3e3a5") + INDUSTRY
        self.assertIn("compat.toml: source commit '4c3e3a5' is not 40 hex digits",
                      Tree(self, manifest, source_md=None).faults())

    def test_a_core_named_twice_and_an_unknown_key(self) -> None:
        manifest = SOURCE + INDUSTRY + INDUSTRY.replace('needs =', 'pinned = "x"\nneeds =')
        self.assertEqual(Tree(self, manifest).faults(), [
            "compat.toml: core tehas-app/tehas-industry is named twice",
            "compat.toml: core tehas-app/tehas-industry: unknown key 'pinned'"])


class Tested(unittest.TestCase):
    def faults(self, body: str) -> list[str]:
        return Tree(self, SOURCE + body).faults()

    def test_a_tested_tag_outside_works_is_named(self) -> None:
        self.assertEqual(self.faults(core(tested='["v2.2.0-beta.3"]')), [
            "compat.toml: core o/r: tested v2.2.0-beta.3 is not in works '>=2.2.0-beta.4, <2.3.0'"])

    def test_a_tag_that_is_no_release_tag_is_named(self) -> None:
        self.assertIn("compat.toml: core o/r: tested '2.2.0' is not a release tag vX.Y.Z or vX.Y.Z-pre",
                      self.faults(core(tested='["2.2.0", "v2.2.0"]')))

    def test_works_with_nothing_tested_claims_too_much(self) -> None:
        self.assertEqual(self.faults(core(tested="[]")), [
            "compat.toml: core o/r: works '>=2.2.0-beta.4, <2.3.0' claims a range no tested tag supports "
            "(fixtures alone support nothing)"])

    def test_no_tested_list_is_named(self) -> None:
        body = '\n[[core]]\nrepo = "o/r"\nfixtures = ["v2.2.0"]\ntested-by = "fixtures"\n'
        self.assertEqual(self.faults(body), [
            "compat.toml: core o/r: no tested list (an empty one is written tested = [])"])


class Works(unittest.TestCase):
    def faults(self, works: str, tested: str = '["v2.2.0-beta.4"]') -> list[str]:
        return Tree(self, SOURCE + core(works=works, tested=tested)).faults()

    def test_the_next_minor_is_not_claimed(self) -> None:
        self.assertEqual(self.faults(">=2.2.0-beta.4, <2.4.0"), [
            "compat.toml: core o/r: works '>=2.2.0-beta.4, <2.4.0' reaches past the minor line "
            "of its tested tags (2.2)"])

    def test_an_older_minor_is_not_claimed(self) -> None:
        self.assertEqual(self.faults(">=2.1.0, <2.3.0"), [
            "compat.toml: core o/r: works '>=2.1.0, <2.3.0' reaches past the minor line of its tested tags (2.2)"])

    def test_the_next_minor_itself_is_not_claimed(self) -> None:
        self.assertEqual(len(self.faults(">=2.2.0-beta.4, <=2.3.0")), 1)

    def test_a_narrower_range_on_the_line_passes(self) -> None:
        self.assertEqual(self.faults(">=2.2.0-beta.4, <=2.2.5"), [])

    def test_a_range_needs_both_bounds(self) -> None:
        self.assertEqual(self.faults(">=2.2.0-beta.4"), [
            "compat.toml: core o/r: works '>=2.2.0-beta.4': needs a lower bound (>= or >) "
            "and an upper bound (< or <=)"])

    def test_a_bad_comparator_is_named(self) -> None:
        self.assertEqual(self.faults("~2.2"), [
            "compat.toml: core o/r: works '~2.2': '~2.2' is not a comparator such as >=2.2.0-beta.4 or <2.3.0"])

    def test_pre_releases_sort_below_their_release(self) -> None:
        self.assertEqual(self.faults(">=2.2.0, <2.3.0"), [
            "compat.toml: core o/r: tested v2.2.0-beta.4 is not in works '>=2.2.0, <2.3.0'"])
        self.assertEqual(self.faults(">=2.2.0-beta.10, <2.3.0", tested='["v2.2.0-beta.9"]'), [
            "compat.toml: core o/r: tested v2.2.0-beta.9 is not in works '>=2.2.0-beta.10, <2.3.0'"])
        self.assertEqual(self.faults(">=2.2.0-beta.4, <2.3.0", tested='["v2.2.0-rc.1", "v2.2.3"]'), [])

    def test_the_next_minors_pre_releases_are_not_on_the_line(self) -> None:
        self.assertEqual(self.faults(">=2.2.0-beta.4, <2.3.0", tested='["v2.2.0-beta.4", "v2.3.0-beta.1"]'), [
            "compat.toml: core o/r: tested v2.3.0-beta.1 is not in works '>=2.2.0-beta.4, <2.3.0'"])
        self.assertIn("compat.toml: core o/r: fixtures v2.3.0-beta.1 is not in works '>=2.2.0-beta.4, <2.3.0'",
                      Tree(self, SOURCE + core(extra='fixtures = ["v2.3.0-beta.1"]\n')).faults())
        self.assertEqual(self.faults(">=2.2.0-beta.4, <2.3.0-rc.1", tested='["v2.3.0-beta.1"]'), [
            "compat.toml: core o/r: works '>=2.2.0-beta.4, <2.3.0-rc.1' reaches past the minor line "
            "of its tested tags (2.3)"])


class Fixtures(unittest.TestCase):
    def faults(self, extra: str, tested: str = "[]") -> list[str]:
        return Tree(self, SOURCE + core(tested=tested, extra=extra)).faults()

    def faults_unclaimed(self, extra: str, tested: str = "[]") -> list[str]:
        return Tree(self, SOURCE + core(works=None, tested=tested, extra=extra)).faults()

    def test_a_fixtures_leg_is_marked_and_supports_no_works(self) -> None:
        marked = 'tested-by = "fixtures"\nfixtures = ["v2.2.0-beta.4"]\n'
        self.assertEqual(self.faults_unclaimed(marked), [])
        self.assertEqual(self.faults(marked), [
            "compat.toml: core o/r: works '>=2.2.0-beta.4, <2.3.0' claims a range no tested tag supports "
            "(fixtures alone support nothing)"])

    def test_a_tag_in_both_tested_and_fixtures_is_named(self) -> None:
        faults = self.faults('tested-by = "fixtures"\nfixtures = ["v2.2.0-beta.4"]\n', tested='["v2.2.0-beta.4"]')
        self.assertIn("compat.toml: core o/r: v2.2.0-beta.4 stands in both tested and fixtures; "
                      "a fixtures leg does not move tested", faults)

    def test_a_core_marked_fixtures_lists_no_tested_tag(self) -> None:
        faults = self.faults('tested-by = "fixtures"\nfixtures = ["v2.2.0-beta.3"]\n', tested='["v2.2.0-beta.4"]')
        self.assertIn('compat.toml: core o/r: tested-by = "fixtures" and tested lists v2.2.0-beta.4; '
                      "a fixtures leg does not move tested", faults)

    def test_fixtures_tags_without_the_mark_are_named(self) -> None:
        self.assertEqual(self.faults_unclaimed('fixtures = ["v2.2.0-beta.4"]\n'), [
            'compat.toml: core o/r: fixtures tags, and tested-by is not "fixtures"'])

    def test_the_mark_without_fixtures_tags_is_named(self) -> None:
        self.assertIn('compat.toml: core o/r: tested-by = "fixtures" and no fixtures tags',
                      self.faults('tested-by = "fixtures"\n', tested='["v2.2.0-beta.4"]'))

    def test_an_unknown_tested_by_and_reach_are_named(self) -> None:
        self.assertEqual(self.faults('tested-by = "hope"\nreach = ["http"]\n', tested='["v2.2.0-beta.4"]'), [
            "compat.toml: core o/r: tested-by 'hope' is not \"release\" or \"fixtures\"",
            "compat.toml: core o/r: reach 'http' is not one of mcp, ssh"])


class Main(unittest.TestCase):
    def run_main(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_compat.main(list(args))
        return code, out.getvalue()

    def test_the_matrix_lists_only_tested_tags(self) -> None:
        tree = Tree(self, SOURCE + INDUSTRY + FACTORY_FIXTURES)
        code, out = self.run_main("--root", tree.root, "--matrix")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"repo": "tehas-app/tehas-industry", "tag": "v2.2.0-beta.4"}])

    def test_the_matrix_leaves_out_a_tag_outside_works(self) -> None:
        tree = Tree(self, SOURCE + core(tested='["v2.2.0-beta.4", "v2.3.0-beta.1"]'))
        code, out = self.run_main("--root", tree.root, "--matrix")
        self.assertEqual(code, 1)
        self.assertNotIn("[{", out)
        doc = check_compat.load(tree.root)
        assert isinstance(doc, dict)
        self.assertEqual(check_compat.matrix(doc), [{"repo": "o/r", "tag": "v2.2.0-beta.4"}])

    def test_notes_must_say_a_core_was_tested_only_on_fixtures(self) -> None:
        tree = Tree(self, SOURCE + INDUSTRY + FACTORY_FIXTURES)
        tree.write("notes.md", "tehas-skills v1.0.0-alpha.1\n\nTested with tehas-app/tehas-factory.\n")
        notes = os.path.join(tree.root, "notes.md")
        code, out = self.run_main("--root", tree.root, "--notes", notes)
        self.assertEqual(code, 1)
        self.assertIn(f"{notes}: does not say that tehas-app/tehas-factory was tested only on fixtures", out)
        tree.write("notes.md", "tehas-app/tehas-factory v2.2.0-beta.3 ran on fixtures only.\n")
        self.assertEqual(self.run_main("--root", tree.root, "--notes", notes)[0], 0)

    def test_notes_need_no_word_when_no_core_is_on_fixtures(self) -> None:
        tree = Tree(self, SOURCE + INDUSTRY)
        tree.write("notes.md", "tehas-skills v1.0.0-alpha.1\n")
        notes = os.path.join(tree.root, "notes.md")
        self.assertEqual(self.run_main("--root", tree.root, "--notes", notes)[0], 0)
        self.assertEqual(self.run_main("--root", tree.root, "--notes", notes + ".gone")[0], 1)

    def test_exit_1_with_the_faults(self) -> None:
        tree = Tree(self, "schema = 2\n")
        code, out = self.run_main("--root", tree.root)
        self.assertEqual(code, 1)
        self.assertIn("compat.toml: schema is 2, not 1", out)


if __name__ == "__main__":
    unittest.main()
