"""Build a reproducible zipapp and three examples from the same renderer."""

import json
import zipfile
from pathlib import Path

from greenflip.demo import demo
from greenflip.report import html


def main():
    out = Path("dist")
    site = out / "site"
    site.mkdir(exist_ok=True, parents=True)
    # ZipInfo uses a fixed timestamp. Keep local mtimes, user permissions and
    # filesystem iteration order out of the single-file distribution.
    files = {"LICENSE": Path("LICENSE"), "__main__.py": Path("greenflip/__main__.py")}
    for path in sorted(Path("greenflip").iterdir()):
        if path.suffix in {".py", ".html"}:
            files[path.as_posix()] = path
    with zipfile.ZipFile(out / "greenflip.pyz", "w") as archive:
        for name, path in files.items():
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(
                entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED
            )
    data = demo()
    assert data["status"] == "review" and data["counts"]["witness"] == 1
    (site / "index.html").write_text(html(dict(data, online=True)), encoding="utf-8")
    weak = demo("weaker")
    assert weak["matrix"]["exit"] == 0 and weak["exit"] == 1
    assert weak["assertions"]["findings"][0]["rule"] == "truth-to-presence"
    (site / "weaker.html").write_text(html(dict(weak, online=True)), encoding="utf-8")
    replay = json.loads(Path("docs/replays/more.json").read_text(encoding="utf-8"))
    (site / "more.html").write_text(
        html(dict(replay, project="more-itertools")), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
