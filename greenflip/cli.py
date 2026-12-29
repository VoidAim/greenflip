"""Separate source inspection from execution of trusted Python repositories."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__
from .demo import demo
from .experiment import compare
from .report import scan_report, source_lines, write
from .scan import scan
from .verdict import CELLS, LABELS


def parser():
    app = argparse.ArgumentParser(
        prog="greenflip",
        description="Inspect changes to Python tests or cross-run trusted revisions.",
    )
    app.add_argument("--version", action="version", version=__version__)
    subs = app.add_subparsers(dest="action", required=True)
    example = subs.add_parser(
        "demo", help="run a built-in example with a green head and a regression"
    )
    example.add_argument("--case", choices=("shipping", "weaker"), default="shipping")
    inspect = subs.add_parser(
        "scan", help="review changes to Python assertions without running project code"
    )
    inspect.add_argument(
        "--format", choices=("text", "json", "markdown"), default="text"
    )
    check = subs.add_parser(
        "compare", help="execute tests from two trusted Git commits"
    )
    for sub in (example, check):
        sub.add_argument(
            "--out", type=Path, help="write HTML, JSON and Markdown to a NEW directory"
        )
    for sub in (inspect, check):
        sub.add_argument("base", help="base Git revision")
        sub.add_argument("head", help="head Git revision")
        sub.add_argument(
            "--repo", type=Path, default=Path.cwd(), help="path to Git repository"
        )
        sub.add_argument(
            "--tests",
            default="tests",
            help="tracked test directory relative to repository root",
        )
    check.add_argument("--runner", choices=("unittest", "pytest"), default="unittest")
    check.add_argument(
        "--pytest-file",
        help="select one .py file under the swapped directory (pytest only)",
    )
    check.add_argument("--timeout", type=int, default=60, help="seconds per attempt")
    check.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="run each cell 1–10 times to detect instability",
    )
    return app


def main(argv=None):
    app = parser()
    args = app.parse_args(argv)
    if getattr(args, "out", None) and (args.out.exists() or args.out.is_symlink()):
        app.error("--out must point to a new directory")
    try:
        if args.action == "scan":
            result = scan(args.repo, args.base, args.head, args.tests)
            if args.format == "json":
                print(json.dumps(result))
            else:
                print(scan_report(result, markdown=args.format == "markdown"), end="")
            return result["exit"]
        if args.action == "demo":
            result = demo(args.case)
        else:
            if not 1 <= args.repeat <= 10 or args.timeout < 1:
                app.error("expected --repeat 1–10 and --timeout >= 1")
            result = compare(
                args.repo,
                args.base,
                args.head,
                args.tests,
                args.runner,
                args.timeout,
                args.repeat,
                args.pytest_file,
            )
        if args.out:
            write(result, args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"greenflip: {exc}", file=sys.stderr)
        return 2
    title = "Greenflip demo" if args.action == "demo" else "Greenflip"
    print(f"{title}   {result['refs']['base'][:9]} → {result['refs']['head'][:9]}")
    print("code   tests    pass   fail   skip  error")
    for key, (code, tests) in CELLS.items():
        s = result["summary"][key]
        print(
            f"{code:6} {tests:6} {s['pass']:6} {s['fail']:6} {s['skip']:6} {s['error']:6}  "
            f"{result['issues'].get(key, '')}".rstrip()
        )
    print(f"\n{result['status'].upper()}  (comparison exit {result['exit']})")
    findings = [r for r in result["rows"] if r["tags"] != ["neutral"]]
    for row in findings[:15]:
        print(
            "  " + ", ".join(LABELS[t] for t in row["tags"]) + "  " + ascii(row["id"])
        )
    if len(findings) > 15:
        print(f"  … {len(findings) - 15} more")
    print("\nRuntime matrix · " + result["matrix"]["status"])
    print("\n".join(source_lines(result, limit=15)))
    if args.out:
        print(f"\nReport: {args.out / 'index.html'}")
    if args.action == "demo":
        return (
            0
            if result["status"] == "review" and result["counts"].get("witness") == 1
            else 2
        )
    return result["exit"]
