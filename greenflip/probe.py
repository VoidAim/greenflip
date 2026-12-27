"""Runs in a child interpreter inside one disposable tree."""

import json
import os
import sys
import unittest

PASS, FAIL, ERROR, SKIP = "pass", "fail", "error", "skip"


class Cases:
    def __init__(self):
        self.rows = {}
        self.duplicate = False
        self.problem = None

    def add(self, key, state):
        if key in self.rows:
            self.duplicate = True
        self.rows[key] = state


class Results(unittest.TestResult):
    """Count subtests at method granularity. Fixture errors also invalidate a run."""

    def __init__(self, cases):
        super().__init__()
        self.cases = cases
        self.active = None

    def startTest(self, test):
        super().startTest(test)
        self.active = test
        self.status = None

    def record(self, test, state):
        if self.active is None:
            self.cases.add(test.id(), state)
            return
        priority = [None, PASS, SKIP, FAIL, ERROR]
        if priority.index(state) > priority.index(self.status):
            self.status = state

    def stopTest(self, test):
        self.cases.add(test.id(), self.status or ERROR)
        self.active = None
        super().stopTest(test)

    def addSuccess(self, test):
        self.record(test, PASS)

    def addFailure(self, test, err):
        # unittest reports setUp/tearDown assertion failures through the
        # same callback as assertions in the test body.
        tb = err[2]
        while tb:
            if tb.tb_frame.f_code.co_name in {
                "_callSetUp",
                "_callTearDown",
                "_callCleanup",
                "setUp",
                "tearDown",
                "asyncSetUp",
                "asyncTearDown",
            }:
                self.record(test, ERROR)
                return
            tb = tb.tb_next
        self.record(test, FAIL)

    def addError(self, test, err):
        self.record(test, ERROR)

    def addSkip(self, test, reason):
        self.record(test, SKIP)

    def addExpectedFailure(self, test, err):
        self.record(test, SKIP)

    def addUnexpectedSuccess(self, test):
        self.record(test, ERROR)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.record(
                test, FAIL if issubclass(err[0], test.failureException) else ERROR
            )


def run_pytest(tests, cases):
    import pytest

    class Plugin:
        def pytest_collectreport(self, report):
            if report.failed:
                cases.problem = "collection failed"

        def pytest_sessionfinish(self, session):
            if not cases.problem and len(cases.rows) != session.testscollected:
                cases.problem = "some collected tests did not run"

        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            report = (yield).get_result()
            key = item.nodeid
            if report.when == "setup":
                cases.add(key, ERROR)
            if report.skipped or hasattr(report, "wasxfail"):
                if report.when != "teardown" or cases.rows[key] == PASS:
                    cases.rows[key] = SKIP
            elif report.failed:
                assertion = call.excinfo and call.excinfo.errisinstance(
                    (AssertionError, pytest.fail.Exception)
                )
                cases.rows[key] = FAIL if report.when == "call" and assertion else ERROR
            elif report.when == "call":
                cases.rows[key] = PASS

    return int(
        pytest.main(
            ["-q", "--rootdir=.", "-p", "no:cacheprovider", "--", tests],
            plugins=[Plugin()],
        )
    )


def main(runner, tests, output):
    sys.path[:0] = [os.path.abspath("src"), os.getcwd()]
    cases = Cases()
    if runner == "unittest":
        top = "." if os.path.isfile(os.path.join(tests, "__init__.py")) else None
        suite = unittest.defaultTestLoader.discover(tests, top_level_dir=top)
        suite.run(Results(cases))
        code = int(any(v in (FAIL, ERROR) for v in cases.rows.values()))
    else:
        code = run_pytest(tests, cases)
    with open(output, "x", encoding="utf-8") as f:
        json.dump(
            {
                "cases": cases.rows,
                "duplicate": cases.duplicate,
                "problem": cases.problem,
            },
            f,
        )
    return code


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
