"""Build portable reports. Never store source, stdout, exception text or local paths."""

import json
import pkgutil
import re

from .assertions import RULES
from .verdict import CELLS, LABELS


def safe(value):
    return re.sub(r"[^a-zA-Z0-9_. /:+-]", lambda m: f"&#{ord(m[0])};", value)


def source_lines(data, markdown=False, limit=None):
    review = data["assertions"]
    findings = review["findings"]
    escape = safe if markdown else ascii
    lines = [
        "### Test source review" if markdown else "Test source review",
        "",
        (
            f"Changed Python files checked {review['checked_files']}/{review['changed_files']}"
            f" · Matched tests {review['paired_tests']} · Review signals {len(findings)}"
        ),
    ]
    if not review["changed_files"]:
        lines.append("No Python files changed in the selected test directory.")
    if review["moves"]:
        lines.append(
            f"Same-definition moves {len(review['moves'])}. Check fixtures and discovery at the new paths."
        )
        for move in review["moves"][:limit]:
            lines.append(
                f"- {escape(move['test'])} · {escape(move['base_path'])}:{move['base_line']} → {escape(move['head_path'])}:{move['head_line']}"
            )
    for item in findings[:limit]:
        line = item["head_line"] or item["base_line"]
        rev = "head" if item["head_line"] else "base"
        delta = f"{item['base_checks']} → {item['head_checks']}"
        lines.append(
            f"- {rev} {escape(item['path'])}:{line} · {escape(item['test'])} "
            f"· {item['rule']} · {delta} checks. {RULES[item['rule']]}"
        )
    for item in review["skipped"][:limit]:
        lines.append(f"- Incomplete · {escape(item['path'])} · {item['reason']}")
    if (
        limit
        and max(len(findings), len(review["skipped"]), len(review["moves"])) > limit
    ):
        lines.append(
            "More entries omitted. Run `greenflip scan BASE HEAD --format json` locally for the full list."
        )
    lines.append(
        "These signals describe edits to checks. Review the intended contract separately."
    )
    return lines


def scan_report(data, markdown=False, limit=None):
    title = "Greenflip · " + data["status"]
    lines = [
        ("## " if markdown else "") + title,
        "",
        f"`{data['refs']['base']}` → `{data['refs']['head']}`",
        "",
        "Static scan only. No project tests ran.",
        "",
        *source_lines(data, markdown, limit),
    ]
    return "\n".join(lines) + "\n"


def markdown(data):
    lines = [
        f"## Greenflip · {data['status']}",
        "",
        f"`{data['refs']['base']}` → `{data['refs']['head']}`",
        "",
        (
            f"Python {data['python']} · {data['runner']} · {safe(data['target'])} · "
            f"{data['repeat']} run(s) per cell"
        ),
        "",
        "| Code | Tests | Pass | Fail | Skip | Error | Run issue |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for key, (code, suite) in CELLS.items():
        s = data["summary"][key]
        lines.append(
            f"| {code} | {suite} | {s['pass']} | {s['fail']} | {s['skip']} | "
            f"{s['error']} | {data['issues'].get(key, '—')} |"
        )
    lines.extend(
        [
            "",
            (
                "Counts use the first attempt. Case order below is BB, BH, HB, HH "
                "(code first, B = base, H = head)."
            ),
            "",
        ]
    )
    findings = [r for r in data["rows"] if r["tags"] != ["neutral"]]
    for row in findings[:40]:
        tags = ", ".join(LABELS[t] for t in row["tags"])
        lines.append(f"- **{tags}** · {safe(row['id'])} · {' / '.join(row['states'])}")
    if len(findings) > 40:
        lines.append(f"- See report.json for the remaining {len(findings) - 40} IDs.")
    if "assertions" in data:
        lines.extend(["", "Runtime matrix · " + data["matrix"]["status"], ""])
        lines.extend(source_lines(data, markdown=True, limit=40))
    lines.extend(
        [
            "",
            (
                "An assertion flip is evidence of a behavioral difference. "
                "Review intended contract changes, renames and shared configuration."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def html(data):
    template = pkgutil.get_data("greenflip", "report.html").decode()
    # The HTML parser recognizes script end tags even inside JS strings.
    compact = {k: v for k, v in data.items() if k != "runs"}
    compact["labels"] = LABELS
    payload = json.dumps(compact, ensure_ascii=True).replace("<", "\\u003c")
    return template.replace("__GREENFLIP_DATA__", payload)


def write(data, out):
    files = {
        "report.json": json.dumps(data, indent=2) + "\n",
        "report.md": markdown(data),
        "index.html": html(data),
    }
    out.mkdir(parents=True, exist_ok=False)
    for name, body in files.items():
        with (out / name).open("x", encoding="utf-8") as f:
            f.write(body)
