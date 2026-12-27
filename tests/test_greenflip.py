import json
import os
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

from greenflip import report
from greenflip.demo import NEW, SHOP, TESTS, checkout_pair, demo
from greenflip.experiment import compare, run_one
from greenflip.snapshot import InputError, git, manifest, resolve, validate
from greenflip.verdict import CELLS, analyze, signals

FIX = SHOP.replace("> 1", "> 0")


class Outcomes(unittest.TestCase):
    def test_all_green(self):
        self.assertEqual(signals(*["pass"] * 4), ["neutral"])

    def test_old_break_is_independent(self):
        self.assertEqual(
            signals("pass", "fail", "fail", "pass"), ["old-break", "witness"]
        )

    def test_discovery(self):
        self.assertIn("drift", signals("missing", "skip", "missing", "pass"))

    def test_all_sixteen_outcomes(self):
        from itertools import product

        for states in product(["pass", "fail"], repeat=4):
            bb, bh, hb, hh = states
            tags = signals(*states)
            self.assertEqual("head-fail" in tags, hh == "fail")
            self.assertEqual("base-fail" in tags, bb == "fail")
            self.assertEqual("witness" in tags, bh == "fail" and hh == "pass")
            self.assertEqual("old-break" in tags, bb == "pass" and hb == "fail")

    def test_flake_invalidates_otherwise_green_matrix(self):
        runs = {k: [{"cases": {"t": "pass"}, "problem": None}] * 2 for k in CELLS}
        runs["BH"][0] = {"cases": {"t": "fail"}, "problem": None}
        r = analyze(runs)
        self.assertEqual(r["exit"], 2)
        self.assertEqual(r["rows"][0]["states"][1], "unstable")
        self.assertNotIn("witness", r["counts"])

    def test_paths(self):
        for path in (
            "",
            "../etc",
            ".git/config",
            "a//b",
            "a/./b",
            "C:/tmp",
            "/tmp",
            "a\\b",
            "a\nb",
        ):
            with self.assertRaises(InputError):
                validate(path)


class Replay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_pair(self, code=FIX, suite=TESTS + NEW, **options):
        checkout_pair(self.root, (SHOP, TESTS), (code, suite))
        return compare(self.root, "HEAD^", "HEAD", **options)

    def test_real_demo(self):
        r = demo()
        self.assertEqual(r["exit"], 1)
        self.assertEqual(r["summary"]["HH"]["fail"], 0)
        self.assertEqual(
            r["counts"],
            {"neutral": 1, "old-break": 1, "removed": 1, "skipped": 1, "witness": 1},
        )

    def test_repeat_and_checkout_integrity(self):
        checkout_pair(self.root, (SHOP, TESTS), (FIX, TESTS + NEW))
        dirty = self.root / "shop.py"
        dirty.write_text("not a python file")
        git(self.root, "add", "shop.py")
        dirty.write_text("not staged")
        (self.root / "local").write_text("private")
        before = git(self.root, "status", "--porcelain")
        head = resolve(self.root, "HEAD")
        with mock.patch.dict(os.environ, {"GIT_DIR": "/does-not-exist"}):
            r = compare(self.root, "HEAD^", "HEAD", repeat=2)
        self.assertEqual(r["exit"], 0)
        self.assertEqual(r["refs"]["head"], head)
        self.assertEqual(r["counts"]["witness"], 1)
        self.assertEqual(len(r["runs"]["BB"]), 2)
        self.assertEqual(before, git(self.root, "status", "--porcelain"))
        self.assertEqual(dirty.read_text(), "not staged")
        self.assertEqual(git(self.root, "show", ":shop.py"), b"not a python file")
        self.assertEqual((self.root / "local").read_text(), "private")
        self.assertNotIn("private", json.dumps(r))

    def test_no_signal(self):
        r = self.run_pair(suite=TESTS)
        self.assertEqual((r["status"], r["exit"]), ("no-signal", 1))

    def test_head_failure(self):
        r = self.run_pair(code=SHOP)
        self.assertEqual((r["status"], r["counts"]["head-fail"]), ("review", 1))

    def test_subtests(self):
        r = self.run_pair(
            suite=TESTS
            + NEW.replace(
                "self.assertTrue(shop.in_stock(1))",
                "with self.subTest(): self.assertTrue(shop.in_stock(1))",
            )
        )
        self.assertEqual(r["exit"], 0)

    def test_import_error_is_not_a_witness(self):
        r = self.run_pair(suite="import missing_dependency_12345\n" + TESTS)
        self.assertEqual(r["exit"], 2)
        self.assertNotIn("witness", r["counts"])

    def test_empty(self):
        self.assertEqual(self.run_pair(suite="")["exit"], 2)

    def test_no_evidence_from_all_skipped(self):
        r = self.run_pair(
            suite=TESTS.replace("class Cart", "@unittest.skip('later')\nclass Cart")
        )
        self.assertEqual(r["exit"], 2)

    def test_timeout(self):
        checkout_pair(self.root, (SHOP, TESTS), (SHOP, "import time; time.sleep(30)"))
        r = run_one(
            self.root,
            manifest(self.root, resolve(self.root, "HEAD")),
            "tests",
            "unittest",
            1,
        )
        self.assertEqual(r["problem"], "timeout")

    def test_invalid_inputs(self):
        checkout_pair(self.root, (SHOP, TESTS), (FIX, TESTS))
        for opts in [
            {"tests": "../tests"},
            {"tests": "missing"},
            {"pytest_file": "a.py"},
            {"pytest_file": "../tests/a.py", "runner": "pytest"},
        ]:
            with self.assertRaises(InputError):
                compare(self.root, "HEAD^", "HEAD", **opts)
        with self.assertRaises(InputError):
            resolve(self.root, "--help")

    def test_no_overwrite(self):
        cmd = [sys.executable, "-m", "greenflip", "demo", "--out", str(self.root)]
        p = subprocess.run(cmd, capture_output=True, check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn(b"new directory", p.stderr)

    def test_reports_and_escaping(self):
        out = self.root / "report"
        r = demo()
        r["rows"][0]["id"] = "</script><img src=x>@all\n# title"
        report.write(r, out)
        self.assertEqual(json.loads((out / "report.json").read_text()), r)
        for name in ["index.html", "report.md"]:
            text = (out / name).read_text()
            self.assertNotIn("</script><img", text)
            self.assertIn(r["refs"]["base"], text)
        with self.assertRaises(FileExistsError):
            report.write(r, out)

    @unittest.skipUnless(find_spec("pytest"), "optional pytest adapter")
    def test_pytest_parametrized(self):
        extra = """\nimport pytest
@pytest.mark.parametrize("n",[1,3])
def test_item(n):
    assert shop.in_stock(n)
"""
        r = self.run_pair(
            suite=TESTS + extra, runner="pytest", pytest_file="test_shop.py"
        )
        self.assertEqual(r["exit"], 0, r["issues"])
        self.assertEqual(r["counts"]["witness"], 1)
        self.assertIn("test_item[1]", r["rows"][0]["id"])

    @unittest.skipUnless(find_spec("pytest"), "optional pytest adapter")
    def test_pytest_exception(self):
        r = self.run_pair(
            suite=TESTS + "\ndef test_bad(): raise TypeError('private')",
            runner="pytest",
        )
        self.assertEqual(r["exit"], 2)
        self.assertNotIn("private", json.dumps(r))

    def test_fixture_assertion_is_not_a_witness(self):
        suite = (
            TESTS
            + """
class New(unittest.TestCase):
    def setUp(self):
        self.assertTrue(shop.in_stock(1))
    def test_guard(self):
        pass
"""
        )
        r = self.run_pair(suite=suite)
        self.assertEqual(r["exit"], 2)
        self.assertNotIn("witness", r["counts"])

    def interrupted_pytest(self, extra):
        checkout_pair(self.root, (SHOP, TESTS), (FIX + "\nNEW=1\n", TESTS + NEW))
        (self.root / "tests/conftest.py").write_text(
            "def pytest_configure(config): config.option.maxfail=1\n"
        )
        (self.root / "tests/test_z.py").write_text(extra)
        git(self.root, "add", ".")
        git(
            self.root,
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-qm",
            "additional tests",
        )
        r = compare(self.root, "HEAD~2", "HEAD", runner="pytest")
        self.assertEqual(r["exit"], 2)
        self.assertNotIn("witness", r["counts"])
        return r["issues"]["BH"]

    @unittest.skipUnless(find_spec("pytest"), "optional pytest adapter")
    def test_partial_collection(self):
        # Only head code has NEW. Base code plus head tests has both a
        # collection error and a failing assertion.
        checkout_pair(self.root, (SHOP, TESTS), (FIX + "\nNEW=1\n", TESTS + NEW))
        (self.root / "tests/test_z.py").write_text("from shop import NEW\n")
        (self.root / "tests/conftest.py").write_text(
            "def pytest_configure(config): config.option.continue_on_collection_errors=True\n"
        )
        git(self.root, "add", ".")
        git(
            self.root,
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-qm",
            "collection test",
        )
        r = compare(self.root, "HEAD~2", "HEAD", runner="pytest")
        self.assertEqual(r["exit"], 2)
        self.assertNotIn("witness", r["counts"])
        self.assertEqual(r["issues"]["BH"], "collection failed")

    @unittest.skipUnless(find_spec("pytest"), "optional pytest adapter")
    def test_fail_fast(self):
        self.assertEqual(
            self.interrupted_pytest("def test_later(): pass\n"),
            "some collected tests did not run",
        )

    def test_fixture_subtest_is_incomplete(self):
        suite = (
            TESTS
            + """
class New(unittest.TestCase):
    def setUp(self):
        with self.subTest(): self.assertTrue(shop.in_stock(1))
    def test_guard(self): pass
"""
        )
        self.assertEqual(self.run_pair(suite=suite)["exit"], 2)

    @unittest.skipUnless(find_spec("pytest"), "optional pytest adapter")
    def test_pytest_with_unittest_fixture(self):
        suite = (
            TESTS
            + """
class New(unittest.TestCase):
    def setUp(self):
        self.assertTrue(shop.in_stock(1))
    def test_guard(self): pass
"""
        )
        self.assertEqual(self.run_pair(suite=suite, runner="pytest")["exit"], 2)
