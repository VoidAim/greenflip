"""Syntactic review signals. Never import, evaluate or publish test expressions."""

import ast
import hashlib
import re
import warnings
from collections import Counter, defaultdict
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
    statement: str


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
            ast.dump(node),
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
    # Bind the documented unittest operands. A message is never a subject.
    params = {
        "assertTrue": ("expr",),
        "assertIsNotNone": ("obj",),
        "assertEqual": ("first", "second"),
        "assertIs": ("expr1", "expr2"),
    }.get(f.attr)
    if not params or any(isinstance(arg, ast.Starred) for arg in call.args):
        return shape("other")
    names = (*params, "msg")
    if len(call.args) > len(names):
        return shape("other")
    bound = dict(zip(names, call.args))
    for kw in call.keywords:
        if kw.arg not in names or kw.arg in bound:
            return shape("other")
        bound[kw.arg] = kw.value
    if not all(name in bound for name in params):
        return shape("other")
    args = [bound[name] for name in params]
    if f.attr == "assertTrue":
        return truth(args[0])
    if f.attr == "assertIsNotNone":
        return shape("presence", args[0])
    if (
        f.attr == "assertIs"
        and isinstance(args[1], ast.Constant)
        and args[1].value is True
    ):
        return shape("truth", args[0])
    return shape("value", *args)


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


def _group(checks):
    # A variable may be reused and checked several times in the same function.
    groups = defaultdict(list)
    for check in checks:
        if check.kind == "constant":
            groups["constant", None].append(check)
        for key in dict.fromkeys(check.subjects):
            groups[check.kind, key].append(check)
    return groups


def _excess(items, other):
    """Find surplus occurrences for one rule and subject, preserving locations."""
    extra = len(items) - len(other)
    if extra <= 0:
        return []
    if not other:
        return items
    # Prefer unchanged statements on the same line, then relocated statements.
    exact = Counter(other)
    syntax = Counter(item.statement for item in other)
    remaining = []
    for item in items:
        if exact[item]:
            exact[item] -= 1
            syntax[item.statement] -= 1
        else:
            remaining.append(item)
    unmatched = []
    for item in remaining:
        if syntax[item.statement]:
            syntax[item.statement] -= 1
        else:
            unmatched.append(item)
    # Other differences such as message edits can make alignment ambiguous.
    return unmatched[-extra:]


def _changes(old, new):
    left, right = _group(old), _group(new)
    added = {
        key: iter(_excess(items, left.get((kind, key), ())))
        for (kind, key), items in right.items()
        if kind == "presence"
    }
    for (kind, key), items in left.items():
        if kind in ("truth", "value") and key in added:
            lost = _excess(items, right.get((kind, key), ()))
            for a, b in zip(lost, added[key]):
                yield kind + "-to-presence", a.line, b.line
    for item in _excess(right["constant", None], left["constant", None]):
        yield "constant-true", None, item.line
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
