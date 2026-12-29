"""Entry point for the read-only composite action. Run with isolated Python."""

import os
import re
import sys
from pathlib import Path

# Import from the pinned action checkout, never from the target project.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from greenflip.report import scan_report
from greenflip.scan import scan


def publish(status, summary, count="", checked=""):
    # Leave counts unknown on preflight failures. Do not imply a clean scan.
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as outputs:
        print(f"status={status}", file=outputs)
        print(f"findings={count}", file=outputs)
        print(f"checked-files={checked}", file=outputs)
    # A path can be unusually long. Bound the summary independently of entry count.
    if len(summary.encode("utf-8")) > 128 * 1024:
        summary = (
            f"## Greenflip · {status}\n\nReview signals {count} · Files checked {checked}\n\n"
            "Summary too large. Run `greenflip scan BASE HEAD --format json` locally."
        )
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
        print(summary, file=output)


def incomplete(message):
    publish("incomplete", "## Greenflip · incomplete\n\n" + message)
    print("::error::" + message)
    return 2


def main():
    base, head = (os.environ[k] for k in ("GREENFLIP_BASE", "GREENFLIP_HEAD"))
    strict = os.environ["GREENFLIP_STRICT"].lower()
    if not all(re.fullmatch(r"[a-f0-9]{40}", rev) for rev in (base, head)):
        return incomplete("Pass two full GitHub commit SHAs to Greenflip.")
    if strict not in ("true", "false"):
        return incomplete("fail-on-review must be true or false.")
    try:
        result = scan(
            os.environ["GITHUB_WORKSPACE"], base, head, os.environ["GREENFLIP_TESTS"]
        )
    except (OSError, ValueError):
        # Neither git stderr nor arbitrary paths should become workflow commands.
        return incomplete(
            "Cannot scan these revisions. Check the test path and fetch both commits."
        )
    notes = result["assertions"]
    count = len(notes["findings"])
    publish(
        result["status"],
        scan_report(result, markdown=True, limit=15),
        count,
        notes["checked_files"],
    )
    print(
        f"Greenflip {result['status']} · Review signals {count}. See the job summary."
    )
    if result["exit"] == 1 and strict == "false":
        return 0
    return result["exit"]


if __name__ == "__main__":
    raise SystemExit(main())
