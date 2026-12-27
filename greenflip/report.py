"""Build portable reports. Never store source, stdout, exception text or local paths."""

import json
import pkgutil
import re

from .verdict import CELLS, LABELS


def markdown(data):
    def safe(value):
        return re.sub(r"[^a-zA-Z0-9_. /:+-]", lambda m: f"&#{ord(m[0])};", value)

    lines = [
        f"## Greenflip · {data['status']}",
        "",
        f"`{data['refs']['base']}` → `{data['refs']['head']}`",
        "",
        f"Python {data['python']} · {data['runner']} · {safe(data['target'])} · "
        f"{data['repeat']} run(s) per cell",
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
            "Counts use the first attempt. Case order below is BB, BH, HB, HH "
            "(code first, B = base, H = head).",
            "",
        ]
    )
    findings = [r for r in data["rows"] if r["tags"] != ["neutral"]]
    for row in findings[:40]:
        tags = ", ".join(LABELS[t] for t in row["tags"])
        lines.append(f"- **{tags}** · {safe(row['id'])} · {' / '.join(row['states'])}")
    if len(findings) > 40:
        lines.append(f"- See report.json for the remaining {len(findings) - 40} IDs.")
    lines.extend(
        [
            "",
            "An assertion flip is evidence of a behavioral difference. "
            "Review intended contract changes, renames and shared configuration.",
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
