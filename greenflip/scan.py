"""Inspect committed test sources without importing either revision."""

import json
import pkgutil
import subprocess
import sys
from collections import Counter

from . import __version__
from .assertions import ScanProblem
from .snapshot import InputError, git, resolve, validate

MAX_FILES = 200
MAX_BLOB = 512 * 1024
MAX_TOTAL = 8 * 1024 * 1024


def _entries(repo, sha, target):
    data = git(
        repo, "--literal-pathspecs", "ls-tree", "-rlz", "--full-tree", sha, "--", target
    )
    files = {}
    for record in data.split(b"\0"):
        if not record:
            continue
        info, filename = record.split(b"\t", 1)
        mode, kind, oid, size = info.split()
        # Unrelated fixtures may be symlinks. Only review regular Python
        # blobs and never follow links or submodules in either revision.
        if not filename.endswith(b".py"):
            continue
        path = validate(filename.decode())
        if kind != b"blob" or mode not in {b"100644", b"100755"}:
            raise InputError("Scan requires regular files in the selected test tree")
        files[path] = (oid.decode("ascii"), int(size))
    return files


def _parse(before, after):
    # Python's AST parser can exhaust its stack on very deep input. Isolate the
    # parser so one bad file cannot take down a comparison or a CI summary.
    source = pkgutil.get_data("greenflip", "assertions.py").decode()
    worker = """
import json, sys
raw = sys.stdin.buffer.read()
split = int(sys.argv[1])
try:
    print(json.dumps(compare_source(raw[:split], raw[split:])))
except ScanProblem as problem:
    print(json.dumps(str(problem)))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", source + worker, str(len(before))],
            input=before + after,
            check=False,
            capture_output=True,
            timeout=5,
        )
    except subprocess.TimeoutExpired as exc:
        raise ScanProblem("parser timed out") from exc
    if proc.returncode:
        raise ScanProblem("parser could not finish")
    try:
        result = json.loads(proc.stdout)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ScanProblem("invalid parser result") from exc
    if isinstance(result, str):
        raise ScanProblem(result)
    return result


def _relocations(findings, added):
    """Keep unique syntax matches visible, without deducing runtime equivalence."""

    def key(item):
        return item["test"], item.get("_identity")

    before = Counter(key(f) for f in findings if f["rule"] == "missing-test")
    after = Counter(key(a) for a in added)
    by_key = {key(a): a for a in added}
    unmatched, moved = [], []
    for finding in findings:
        identity = key(finding)
        finding.pop("_identity", None)
        if before[identity] == 1 and after[identity] == 1:
            other = by_key[identity]
            moved.append(
                {
                    "test": finding["test"],
                    "base_path": finding["path"],
                    "base_line": finding["base_line"],
                    "head_path": other["path"],
                    "head_line": other["line"],
                }
            )
        else:
            unmatched.append(finding)
    return unmatched, moved


def audit(repo, refs, target):
    """Compare changed Python files in the exact committed scope."""
    old, new = (_entries(repo, refs[k], target) for k in ("base", "head"))
    if not old and not new:
        raise InputError("No tracked Python files in the specified test scope")
    paths = sorted(p for p in old.keys() | new.keys() if old.get(p) != new.get(p))
    if len(paths) > MAX_FILES:
        raise InputError(
            f"More than {MAX_FILES} changed Python files. Narrow the test scope."
        )
    findings = []
    additions = []
    skipped = []
    paired = 0
    budget = MAX_TOTAL

    def blob(entry):
        return git(repo, "cat-file", "blob", entry[0]) if entry else b""

    for path in paths:
        a, b = old.get(path), new.get(path)
        size_a = a[1] if a else 0
        size_b = b[1] if b else 0
        try:
            if max(size_a, size_b) > MAX_BLOB or size_a + size_b > budget:
                raise ScanProblem("source size limit")
            budget -= size_a + size_b
            count, changes, added = _parse(blob(a), blob(b))
        except ScanProblem as exc:
            skipped.append({"path": path, "reason": str(exc)})
            continue
        paired += count
        findings.extend(dict(change, path=path) for change in changes)
        additions.extend(dict(item, path=path) for item in added)
    findings, moves = _relocations(findings, additions)
    return {
        "moves": moves,
        "changed_files": len(paths),
        "checked_files": len(paths) - len(skipped),
        "paired_tests": paired,
        "findings": findings,
        "skipped": skipped,
    }


def scan(repo, base, head, tests="tests"):
    tests = validate(tests.rstrip("/"))
    if tests.startswith("-"):
        raise InputError("Test directory cannot start with a dash")
    refs = {"base": resolve(repo, base), "head": resolve(repo, head)}
    review = audit(repo, refs, tests + "/")
    code = 2 if review["skipped"] else int(bool(review["findings"]))
    return {
        "schema": 1,
        "kind": "scan",
        "version": __version__,
        "refs": refs,
        "tests": tests,
        "status": ("no-findings", "review", "incomplete")[code],
        "exit": code,
        "assertions": review,
    }
