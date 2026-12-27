"""Compare matched IDs in each column. Never infer an author's intent."""

from collections import Counter

CELLS = {
    "BB": ("base", "base"),
    "BH": ("base", "head"),
    "HB": ("head", "base"),
    "HH": ("head", "head"),
}

LABELS = {
    "old-break": "Old test breaks",
    "removed": "Missing ID",
    "skipped": "Newly skipped",
    "head-fail": "Head failure",
    "base-fail": "Base failure",
    "witness": "Fix witness",
    "drift": "Discovery changed",
    "neutral": "No flip",
    "unknown": "Inconclusive",
}


def signals(bb, bh, hb, hh):
    tags = []
    if bb == "pass" and hb == "fail":
        tags.append("old-break")
    if bb in ("pass", "fail") and hh == "missing":
        tags.append("removed")
    if bb in ("pass", "fail") and hh == "skip":
        tags.append("skipped")
    if hh == "fail":
        tags.append("head-fail")
    if bb == "fail":
        tags.append("base-fail")
    if bh == "fail" and hh == "pass":
        tags.append("witness")
    for a, b in ((bb, hb), (bh, hh)):
        if a != b and {a, b} & {"skip", "missing"}:
            tags.append("drift")
            break
    return tags or ["neutral"]


def analyze(runs):
    issues, summary, ids = {}, {}, set()
    for key in CELLS:
        attempts = runs[key]
        counts = Counter(attempts[0]["cases"].values())
        summary[key] = {s: counts[s] for s in ("pass", "fail", "skip", "error")}
        for attempt in attempts:
            ids.update(attempt["cases"])
            if attempt["problem"]:
                issues[key] = attempt["problem"]
            elif attempt["cases"] != attempts[0]["cases"]:
                issues[key] = "unstable test outcomes or IDs"
    rows = []
    for name in sorted(ids):
        states = []
        for key in CELLS:
            observed = {r["cases"].get(name, "missing") for r in runs[key]}
            states.append(next(iter(observed)) if len(observed) == 1 else "unstable")
        rows.append(
            {
                "id": name,
                "states": states,
                "tags": ["unknown"] if issues else signals(*states),
            }
        )
    order = list(LABELS)
    rows.sort(
        key=lambda row: (
            order.index(row["tags"][0]),
            not (set(row["states"]) & {"error", "unstable", "fail"}),
        )
    )
    totals = dict(Counter(tag for row in rows for tag in row["tags"]))
    if issues:
        status, exit_code = "incomplete", 2
    elif set(totals) - {"neutral", "witness"}:
        status, exit_code = "review", 1
    elif "witness" in totals:
        status, exit_code = "witnessed", 0
    else:
        status, exit_code = "no-signal", 1
    return {
        "summary": summary,
        "issues": issues,
        "rows": rows,
        "counts": totals,
        "status": status,
        "exit": exit_code,
    }
