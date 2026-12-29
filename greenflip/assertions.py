"""Syntactic review signals. Never import, evaluate or publish test expressions."""

import ast
import hashlib
import re
import warnings
from collections import Counter
from dataclasses import dataclass

# Only these short, fixed descriptions leave the analyzer, alongside identifiers
# and line numbers. Keep the Chinese renderer in report.html in sync.
RULES = {
    "truth-to-presence": "A truth check became a non-None check. False now passes this check.",
    "value-to-presence": "A value comparison became a non-None check. Verify the expected value.",
    "constant-true": "A new assertion always checks the literal True. Restore a meaningful input.",
    "fewer-checks": "This test has fewer direct checks. Look for moved assertions or helpers.",
    "missing-test": "A test with checks disappeared from this path. Check for a rename or move.",
}


class ScanProblem(ValueError):
    """A safe, fixed reason why a source comparison was unavailable."""


@dataclass(frozen=True)
class Check:
    kind: str
    subjects: tuple
    line: int


def _check(node):
    """Recognize only simple assertions. Keep other checks for counting."""
    if not isinstance(node, (ast.Assert, ast.Expr)):
        return None
    line = node.lineno

    def shape(kind, *args):
        # A constant by itself is not a useful key for matching two statements.
        return Check(
            kind,
            tuple(ast.dump(a) for a in args if not isinstance(a, ast.Constant)),
            line,
        )

    def truth(expr):
        if isinstance(expr, ast.Constant) and expr.value is True:
            return shape("constant")
        if isinstance(expr, ast.Compare) and len(expr.ops) == 1:
            left, op, right = expr.left, expr.ops[0], expr.comparators[0]
            if isinstance(right, ast.Constant):
                if isinstance(op, ast.IsNot) and right.value is None:
                    return shape("presence", left)
                if isinstance(op, ast.Is) and right.value is True:
                    return shape("truth", left)
            if isinstance(op, (ast.Eq, ast.Is)):
                return shape("value", left, right)
        return shape("truth", expr)

    if isinstance(node, ast.Assert):
        return truth(node.test)
    if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
        return None
    call = node.value
    f = call.func
    if not (
        isinstance(f, ast.Attribute)
        and isinstance(f.value, ast.Name)
        and f.value.id == "self"
        and f.attr.startswith("assert")
    ):
        return None
    args = call.args
    if f.attr == "assertTrue" and args:
        return truth(args[0])
    if f.attr == "assertIsNotNone" and args:
        return shape("presence", args[0])
    if f.attr in ("assertEqual", "assertIs") and len(args) >= 2:
        if (
            f.attr == "assertIs"
            and isinstance(args[1], ast.Constant)
            and args[1].value is True
        ):
            return shape("truth", args[0])
        return shape("value", *args[:2])
    return shape("other")


def _checks(fn):
    # Count nested statements (including subtests), never definitions inside a test.
    stack = list(reversed(fn.body))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        check = _check(node)
        if check:
            yield check
        elif not isinstance(node, ast.expr):
            stack.extend(reversed(list(ast.iter_child_nodes(node))))


def _decode(source):
    # Read the PEP 263 declaration without looking up a codec from input.
    text = source.decode("utf-8-sig")
    for line in text.split("\n", 2)[:2]:
        raw = line.lstrip(" \t\f")
        if raw and not raw.startswith("#"):
            break
        declared = re.match(r"^#.*?coding[:=][ \t]*([-\w.]+)", raw)
        if declared and declared[1].lower().replace("_", "-") not in ("utf-8", "utf8"):
            raise ScanProblem("unsupported source encoding")
        if declared:
            break
    return text


def _tests(source):
    try:
        # A string keeps source coding declarations from invoking arbitrary codecs.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            module = ast.parse(_decode(source))
        found = {}
        pending = [("", module.body)]
        while pending:
            prefix, body = pending.pop()
            for node in body:
                if isinstance(node, ast.ClassDef):
                    pending.append((prefix + node.name + ".", node.body))
                elif isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and node.name.startswith("test"):
                    name = prefix + node.name
                    if len(name) > 1024:
                        raise ScanProblem("test identifier too long")
                    if name in found:
                        raise ScanProblem("duplicate test definition")
                    found[name] = (node, list(_checks(node)))
        return found
    except (SyntaxError, UnicodeError, RecursionError, OverflowError) as exc:
        raise ScanProblem("unsupported Python source") from exc


def _changes(old, new):
    # Compare the set of expectations, not statement positions. An existing
    # non-None check must not explain a missing truth check in a different line.
    def targets(checks, kind):
        return {x for c in checks if c.kind == kind for x in c.subjects}

    lines = {
        k: c.line for c in reversed(new) if c.kind == "presence" for k in c.subjects
    }
    added = lines.keys() - targets(old, "presence")
    alerts = set()
    for kind in ("truth", "value"):
        lost = targets(old, kind) - targets(new, kind)
        for item in old:
            if item.kind != kind:
                continue
            for key in item.subjects:
                if key in added and key in lost and key not in alerts:
                    alerts.add(key)
                    yield kind + "-to-presence", item.line, lines[key]
    counts = Counter(c.kind for c in old)
    literal = [c for c in new if c.kind == "constant"]
    if len(literal) > counts["constant"]:
        yield "constant-true", None, literal[counts["constant"]].line
    if len(old) > len(new):
        yield "fewer-checks", None, None


def _identity(node):
    # Private matching key only. Include decorators, signature and body.
    return hashlib.sha256(ast.dump(node).encode("utf-8")).hexdigest()


def compare_source(before, after):
    """Return counts and review locations. No source or exception text in results."""
    old, new = _tests(before), _tests(after)
    findings = []
    for name, (base_node, left) in old.items():
        head_node, right = new.get(name, (None, []))
        if head_node is None:
            changes = [("missing-test", None, None)] if left else []
        else:
            changes = _changes(left, right)
        for rule, a, b in changes:
            findings.append(
                {
                    "test": name,
                    "rule": rule,
                    "base_line": a or base_node.lineno,
                    "head_line": b or (head_node.lineno if head_node else None),
                    "base_checks": len(left),
                    "head_checks": len(right),
                }
            )
            if head_node is None:
                findings[-1]["_identity"] = _identity(base_node)
    added = [
        {"test": name, "line": node.lineno, "_identity": _identity(node)}
        for name, (node, checks) in new.items()
        if name not in old and checks
    ]
    return len(old.keys() & new.keys()), findings, added
