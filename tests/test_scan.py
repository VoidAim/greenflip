"""Public commands and source-only controls for the test change review."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

from greenflip.assertions import ScanProblem, compare_source
from greenflip.demo import NEW, SHOP, TESTS, checkout_pair, demo
from greenflip.experiment import compare
from greenflip.report import markdown, scan_report
from greenflip.scan import scan
from greenflip.snapshot import InputError, git, resolve


class SourceRules(unittest.TestCase):
    def test_encoding_declarations_are_not_codec_lookups(self):
        definition = b"def test_uses_value(): assert foo()\n"
        for cookie in [b"# coding: latin-1\n", b"#!/bin/python\n# coding=untrusted\n"]:
            with self.assertRaisesRegex(ScanProblem, "unsupported source encoding"):
                compare_source(definition, cookie + definition)
        self.assertEqual(
            compare_source(definition, b"\xef\xbb\xbf# coding: utf-8\n" + definition),
            (1, [], []),
        )

    def test_with_statement_and_nested_checks(self):
        source = b"""def test_example():
    with resource() as x:
        assert x
    def helper():
        assert other
"""
        count, notes, _ = compare_source(
            source, source.replace(b"assert x", b"assert x is not None")
        )
        self.assertEqual(count, 1)
        self.assertEqual([n["rule"] for n in notes], ["truth-to-presence"])
        self.assertEqual(notes[0]["head_checks"], 1)

    def changed(self, before, after):
        def source(body):
            return ("async def test_case():\n    " + body + "\n").encode()

        _, entries, _ = compare_source(source(before), source(after))
        return [e["rule"] for e in entries]

    def test_presence_replaces_a_specific_check(self):
        for old, new, rule in [
            ("assert api.check(1)", "assert api.check(1) is not None", "truth"),
            ("self.assertTrue(f(), 'why')", "self.assertIsNotNone(f())", "truth"),
            ("assert value is True", "assert value is not None", "truth"),
            ("self.assertIs(f(), True)", "assert f() is not None", "truth"),
            ("assert 4 == result", "assert result is not None", "value"),
            ("self.assertEqual(f(), 4)", "self.assertIsNotNone(f())", "value"),
        ]:
            with self.subTest(old=old):
                self.assertEqual(self.changed(old, new), [rule + "-to-presence"])
                self.assertEqual(self.changed(new, old), [])

    def test_keyword_operands_and_messages(self):
        for old, new, kind in [
            ("self.assertTrue(expr=f())", "self.assertIsNotNone(obj=f())", "truth"),
            ("self.assertTrue(msg='why', expr=f())", "assert f() is not None", "truth"),
            (
                "self.assertEqual(second=3, first=f())",
                "self.assertIsNotNone(f())",
                "value",
            ),
            (
                "self.assertIs(f(), expr2=True)",
                "self.assertIsNotNone(obj=f(), msg='why')",
                "truth",
            ),
        ]:
            self.assertEqual(self.changed(old, new), [kind + "-to-presence"])
        self.assertEqual(
            self.changed("self.assertTrue(x, msg=y)", "self.assertIsNotNone(obj=y)"), []
        )
        self.assertEqual(
            self.changed("self.assertTrue(*args)", "self.assertIsNotNone(obj=args)"), []
        )

    def test_preserve_multiplicity_and_locations(self):
        before = b"def test_price():\n    ok = cost(60)\n    assert ok\n    ok = cost(50)\n    assert ok\n"
        for line in (3, 5):
            rows = before.splitlines(keepends=True)
            rows[line - 1] = b"    assert ok is not None\n"
            after = b"".join(rows)
            _, findings, _ = compare_source(before, after)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0]["rule"], "truth-to-presence")
            self.assertEqual(
                (findings[0]["base_line"], findings[0]["head_line"]), (line, line)
            )
            both = after.replace(b"assert ok\n", b"assert ok is not None\n")
            _, findings, _ = compare_source(after, both)
            self.assertEqual([f["head_line"] for f in findings], [8 - line])
        self.assertEqual(self.changed("assert x; assert x", "assert x; assert x"), [])
        self.assertEqual(
            self.changed(
                "assert x; assert y is not None", "assert y is not None; assert x"
            ),
            [],
        )

    def test_new_literal_avoids_an_unchanged_literal(self):
        old = b"def test_x():\n    assert x, 'boundary'\n    assert True, 'legacy'\n"
        for prefix in (b"", b"# inserted\n"):
            _, notes, _ = compare_source(
                old, prefix + old.replace(b"assert x", b"assert True")
            )
            self.assertEqual([x["rule"] for x in notes], ["constant-true"])
            self.assertEqual(notes[0]["head_line"], 2 + int(bool(prefix)))

    def test_unchanged_or_unrelated_checks(self):
        for old, new in [
            ("assert total(50)", "assert total(51) is not None"),
            ("assert target", "assert other is not None"),
            ("assert a; assert b", "assert b; assert a"),
            ("assert a", "assert a; assert a is not None"),
            ("assert state", "self.assertTrue(state)"),
            ("assert name, 'a'", "assert name, 'b'"),
            ("assert value == 5", "assert value == 6"),
            ("assert value", "log('assertIsNotNone(value)'); assert value"),
        ]:
            with self.subTest(old=old):
                self.assertEqual(self.changed(old, new), [])

    def test_control_over_literal_and_reduction(self):
        self.assertEqual(self.changed("assert a", "assert True"), ["constant-true"])
        self.assertEqual(self.changed("assert a", "pass"), ["fewer-checks"])
        self.assertEqual(
            self.changed("self.assertTrue(a)", "self.assertTrue(True)"),
            ["constant-true"],
        )
        self.assertEqual(
            self.changed("assert a; assert a is not None", "assert a is not None"),
            ["fewer-checks"],
        )
        self.assertEqual(self.changed("assert True", "assert True"), [])

    def test_methods_in_distinct_classes_do_not_match(self):
        old = b"class A:\n    def test_x(self): assert self.item\n"
        new = old.replace(b"class A", b"class B").replace(
            b"self.item", b"self.item is not None"
        )
        count, findings, _ = compare_source(old, new)
        self.assertEqual(count, 0)
        self.assertEqual([f["rule"] for f in findings], ["missing-test"])

    def test_ambiguous_definitions_do_not_pick_a_winner(self):
        definition = b"def test_dup(): assert value\n"
        with self.assertRaisesRegex(ScanProblem, "duplicate"):
            compare_source(definition, definition * 2)


WEAK = (
    TESTS.replace(
        "assertTrue(shop.ships_free(50))", "assertIsNotNone(shop.ships_free(50))"
    )
    + NEW
)
FIX = SHOP.replace("> 1", "> 0")


class SourceRepo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "example"
        self.repo.mkdir()

    def pair(self, tests=WEAK, prefix=""):
        checkout_pair(self.repo, (SHOP, prefix + TESTS), (FIX, prefix + tests))

    def commit(self):
        git(self.repo, "add", ".")
        git(
            self.repo,
            "-c",
            "user.name=Example",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-qm",
            "source change",
        )

    def cli(self, *args):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "greenflip",
                "scan",
                "HEAD^",
                "HEAD",
                "--repo",
                str(self.repo),
                *args,
            ],
            text=True,
            check=False,
            capture_output=True,
        )

    def test_new_suite_passes_all_five_but_static_signal_is_visible(self):
        self.pair()
        report = compare(self.repo, "HEAD^", "HEAD", repeat=2)
        self.assertEqual(report["exit"], 1)
        self.assertEqual(report["status"], "review")
        self.assertEqual(report["matrix"], {"status": "witnessed", "exit": 0})
        self.assertEqual(report["summary"]["HH"]["pass"], 5)
        row = next(r for r in report["rows"] if r["id"].endswith("test_free_shipping"))
        self.assertEqual(row["states"], ["pass"] * 4)
        self.assertEqual(row["tags"], ["neutral"])
        self.assertIn("truth-to-presence", markdown(report))
        self.assertIn("tests/test_shop.py:6", markdown(report))

    def test_no_execution_and_committed_sources_only(self):
        side_effect = self.root / "executed"
        marker = (
            "from pathlib import Path\nPath(" + repr(str(side_effect)) + ").touch()\n"
        )
        self.pair(prefix=marker)
        (self.repo / "tests/test_shop.py").write_text("invalid!")
        dirty = git(self.repo, "status", "--porcelain")
        child = self.cli("--format", "json")
        self.assertEqual(child.returncode, 1, child.stderr)
        data = json.loads(child.stdout)
        self.assertEqual(data["status"], "review")
        self.assertEqual(data["assertions"]["findings"][0]["rule"], "truth-to-presence")
        self.assertNotIn(str(side_effect), child.stdout)
        self.assertNotIn("assertIsNotNone", child.stdout)
        self.assertNotIn("_identity", child.stdout)
        self.assertFalse(side_effect.exists())
        self.assertEqual(dirty, git(self.repo, "status", "--porcelain"))

    def test_scan_exit_codes_and_markdown(self):
        self.pair(tests=TESTS + NEW)
        result = self.cli("--format", "markdown")
        self.assertEqual(result.returncode, 0)
        self.assertIn("No project tests ran", result.stdout)
        for path in ("not_found", "../outside", "tests*", "/tests"):
            self.assertEqual(self.cli("--tests", path).returncode, 2)
        unchanged = scan(self.repo, "HEAD", "HEAD")
        self.assertEqual(unchanged["assertions"]["checked_files"], 0)
        self.assertIn("No Python files changed", scan_report(unchanged))

    def test_incomplete_takes_precedence(self):
        self.pair(prefix="raise RuntimeError('not in report')\n")
        result = compare(self.repo, "HEAD^", "HEAD")
        self.assertEqual(result["exit"], 2)
        self.assertTrue(result["assertions"]["findings"])
        self.assertNotIn("not in report", json.dumps(result))

    @unittest.skipUnless(find_spec("pytest"), "optional pytest adapter")
    def test_pytest_file_only_checks_selected_source(self):
        self.pair(tests=TESTS)
        other = self.repo / "tests/test_other.py"
        other.write_text("def test_count(): assert len('one')\n")
        self.commit()
        other.write_text("def test_count(): assert len('one') is not None\n")
        (self.repo / "tests/test_shop.py").write_text(TESTS + NEW)
        self.commit()
        self.assertEqual(scan(self.repo, "HEAD^", "HEAD")["exit"], 1)
        result = compare(
            self.repo, "HEAD^", "HEAD", runner="pytest", pytest_file="test_shop.py"
        )
        self.assertEqual(result["assertions"]["changed_files"], 1)
        self.assertEqual(result["assertions"]["findings"], [])
        self.assertEqual(result["status"], "no-signal")

    def test_unavailable_worker_does_not_return_a_clean_report(self):
        self.pair()
        with mock.patch(
            "greenflip.scan._parse", side_effect=ScanProblem("parser timed out")
        ):
            data = scan(self.repo, "HEAD^", "HEAD")
        self.assertEqual(data["exit"], 2)
        self.assertIn("parser timed out", scan_report(data, markdown=True))

    def test_parser_problems_and_limits_are_explicit(self):
        self.pair(tests=WEAK + "\nSECRET invalid.\n")
        result = self.cli("--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("SECRET", result.stdout + result.stderr)
        self.assertEqual(
            json.loads(result.stdout)["assertions"]["skipped"][0]["reason"],
            "unsupported Python source",
        )
        with mock.patch("greenflip.scan.MAX_BLOB", 20):
            report = scan(self.repo, "HEAD^", "HEAD")
            self.assertEqual(report["exit"], 2)
            self.assertEqual(report["assertions"]["checked_files"], 0)
        with mock.patch("greenflip.scan.MAX_FILES", 0), self.assertRaises(InputError):
            scan(self.repo, "HEAD^", "HEAD")

    @unittest.skipUnless(
        hasattr(os, "symlink") and os.name == "posix", "symlink support"
    )
    def test_never_follow_links(self):
        self.pair()
        link = self.repo / "tests/resource"
        link.symlink_to(self.root / "unrelated")
        self.commit()
        self.assertEqual(self.cli().returncode, 0)
        link.rename(link.with_suffix(".py"))
        self.commit()
        self.assertEqual(self.cli().returncode, 2)

    def test_relocation_is_distinct_and_requires_unique_identical_source(self):
        self.pair(tests=TESTS)
        tests = self.repo / "tests"
        old = tests / "test_shop.py"
        old.rename(tests / "test_moved.py")
        self.commit()
        result = scan(self.repo, "HEAD^", "HEAD")
        self.assertEqual(result["exit"], 0)
        self.assertEqual(len(result["assertions"]["moves"]), 4)
        self.assertNotIn("_identity", json.dumps(result))
        (tests / "test_moved.py").unlink()
        for part in ("a", "b"):
            (tests / ("test_" + part + ".py")).write_text(TESTS)
        self.commit()
        result = scan(self.repo, "HEAD^", "HEAD")
        self.assertEqual(result["exit"], 1)
        self.assertEqual(len(result["assertions"]["findings"]), 4)
        self.assertEqual(result["assertions"]["moves"], [])

    def test_modified_move_is_a_review_signal(self):
        self.pair(tests=TESTS)
        tests = self.repo / "tests"
        (tests / "test_shop.py").unlink()
        (tests / "test_other.py").write_text(WEAK)
        self.commit()
        report = scan(self.repo, "HEAD^", "HEAD")
        self.assertEqual(len(report["assertions"]["moves"]), 3)
        self.assertEqual(
            report["assertions"]["findings"][0]["test"], "Cart.test_free_shipping"
        )
        self.assertEqual(report["exit"], 1)

    def test_report_escapes_finding_metadata(self):
        data = demo("weaker")
        data["assertions"]["findings"][0]["path"] = "@a<img src=x>|#bad"
        self.assertNotIn("@a", markdown(data))
        self.assertNotIn("<img", markdown(data))

    def test_composite_action_advisory_and_strict(self):
        self.pair(prefix="raise RuntimeError('never run')\n")
        # The checked-out target must not be a module search root.
        (self.repo / "greenflip.py").write_text("raise RuntimeError('wrong import')\n")
        cli = Path(__file__).resolve().parents[1] / "tools" / "action.py"
        for switch, expected in [("true", 1), ("false", 0), ("invalid", 2)]:
            env = dict(
                os.environ,
                GITHUB_OUTPUT=str(self.root / "out"),
                GITHUB_STEP_SUMMARY=str(self.root / "summary"),
                GITHUB_WORKSPACE=str(self.repo),
                GREENFLIP_BASE=resolve(self.repo, "HEAD^"),
                GREENFLIP_HEAD=resolve(self.repo, "HEAD"),
                GREENFLIP_TESTS="tests",
                GREENFLIP_STRICT=switch,
            )
            child = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(cli)],
                check=False,
                env=env,
                cwd=self.repo,
                text=True,
                capture_output=True,
            )
            self.assertEqual(child.returncode, expected, child.stderr)
        self.assertEqual(
            (self.root / "out").read_text(),
            "status=review\nfindings=1\nchecked-files=1\n" * 2
            + "status=incomplete\nfindings=\nchecked-files=\n",
        )
        self.assertIn("truth-to-presence", (self.root / "summary").read_text())
