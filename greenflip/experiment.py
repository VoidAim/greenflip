"""Four independent processes with the same interpreter, discovery and timeout."""

import json
import os
import pkgutil
import signal
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from . import __version__
from .scan import audit
from .snapshot import InputError, manifest, materialize, partition, resolve, validate
from .verdict import CELLS, analyze


def run_one(repo, tree, tests, runner, timeout):
    with TemporaryDirectory(prefix="greenflip-") as directory:
        root = Path(directory) / "tree"
        root.mkdir()
        materialize(repo, tree, root)
        output = root.parent / "result.json"
        source = pkgutil.get_data("greenflip", "probe.py").decode()
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("GIT_", "PYTEST_", "PYTHON"))
        }
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        start = monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", source, runner, tests, str(output)],
            cwd=root,
            env=env,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        problem = None
        try:
            proc.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            proc.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
            problem = "timeout"
        result = {"exit": proc.returncode, "ms": round((monotonic() - start) * 1000)}
        rows = {}
        if not problem:
            if not output.is_file():
                problem = "runner did not finish (check dependencies and discovery)"
            else:
                data = json.loads(output.read_text(encoding="utf-8"))
                rows = data["cases"]
                if data["duplicate"]:
                    problem = "duplicate test ID"
                elif data["problem"]:
                    problem = data["problem"]
                elif proc.returncode not in (0, 1):
                    problem = f"runner exit {proc.returncode}"
                elif "error" in rows.values():
                    problem = "test, import or fixture error"
                elif not (set(rows.values()) & {"pass", "fail"}):
                    problem = "no executed tests"
                elif proc.returncode != int("fail" in rows.values()):
                    problem = "exit code disagrees with cases"
        return dict(result, cases=rows, problem=problem)


def compare(
    repo,
    base,
    head,
    tests="tests",
    runner="unittest",
    timeout=60,
    repeat=1,
    pytest_file=None,
):
    tests = validate(tests.rstrip("/"))
    if tests.startswith("-"):
        raise InputError("Test directory cannot start with a dash")
    target = tests
    if pytest_file:
        if runner != "pytest" or not pytest_file.endswith(".py"):
            raise InputError(
                "--pytest-file requires --runner pytest and a .py filename"
            )
        target = tests + "/" + validate(pytest_file)
    refs = {"base": resolve(repo, base), "head": resolve(repo, head)}
    trees = {k: partition(manifest(repo, sha), tests) for k, sha in refs.items()}
    for ref, (_, suite) in trees.items():
        if pytest_file and target not in suite:
            raise InputError(f"Missing {target} at {ref}")
        if not suite:
            raise InputError(f"No tracked files in {tests!r} at {ref}")
    assertions = audit(repo, refs, target if pytest_file else tests + "/")
    runs = {}
    for key, (code, suite) in CELLS.items():
        tree = {**trees[code][0], **trees[suite][1]}
        runs[key] = [
            run_one(repo, tree, target, runner, timeout) for _ in range(repeat)
        ]

    def changed(i):
        old, new = trees["base"][i], trees["head"][i]
        return sorted(p for p in old.keys() | new.keys() if old.get(p) != new.get(p))

    result = analyze(runs)
    # Keep the original four-cell result distinct from static review signals.
    matrix = {"status": result["status"], "exit": result["exit"]}
    if assertions["skipped"]:
        result.update(status="incomplete", exit=2)
    elif assertions["findings"] and result["exit"] != 2:
        result.update(status="review", exit=1)
    return {
        "schema": 1,
        "version": __version__,
        "refs": refs,
        "tests": tests,
        "target": target,
        "runner": runner,
        "python": sys.version.split()[0],
        "repeat": repeat,
        "timeout": timeout,
        "changed": {"code": changed(0), "tests": changed(1)},
        "runs": runs,
        "matrix": matrix,
        "assertions": assertions,
        **result,
    }
