"""Reproduce the frozen 100-change study against local Git object stores."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from greenflip.scan import scan

MANIFEST = Path(__file__).resolve().parents[1] / "docs/replays/scan.csv"


def measured(result):
    review = result["assertions"]
    kinds = Counter(f["rule"] for f in review["findings"])
    warnings = len(review["findings"])
    return {
        "changed": review["changed_files"],
        "checked": review["checked_files"],
        "matched": review["paired_tests"],
        "moves": len(review["moves"]),
        "warnings": warnings,
        "exit": result["exit"],
        "missing": kinds["missing-test"],
        "fewer": kinds["fewer-checks"],
        "other": warnings - kinds["missing-test"] - kinds["fewer-checks"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="directory containing the five bare clones"
    )
    args = parser.parse_args()
    with MANIFEST.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    repos = Counter(row["repo"] for row in rows)
    if (
        len(repos) != 5
        or set(repos.values()) != {20}
        or len({(r["repo"], r["number"]) for r in rows}) != 100
    ):
        parser.error("Expected 20 distinct changes for each of five projects")
    changed = matched = flagged = incomplete = 0
    totals = Counter()
    for row in rows:
        name = row["repo"].split("/")[1]
        result = scan(args.directory / (name + ".git"), row["base"], row["head"])
        counts = measured(result)
        for key, observed in counts.items():
            if observed != int(row[key]):
                parser.error(
                    f"{name} #{row['number']} {key} changed from {row[key]} to {observed}"
                )
        changed += counts["changed"] > 0
        matched += counts["matched"] > 0
        flagged += counts["warnings"] > 0
        incomplete += counts["exit"] == 2
        totals.update(counts)
    print(
        f"{len(rows)} revisions · {changed} with changes · {matched} with matched tests"
    )
    print(
        f"{flagged} for review · {incomplete} incomplete · {totals['checked']} files scanned"
    )
    print(
        f"{totals['moves']} moves · {totals['missing']} missing · {totals['fewer']} fewer checks · {totals['other']} other"
    )


if __name__ == "__main__":
    main()
