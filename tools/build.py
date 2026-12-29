"""Build the stdlib zipapp and two static examples from the same renderer."""

import json
import shutil
import tempfile
import zipapp
from pathlib import Path

from greenflip.demo import demo
from greenflip.report import html


def main():
    out = Path("dist")
    site = out / "site"
    site.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        target = root / "greenflip"
        target.mkdir()
        for path in Path("greenflip").iterdir():
            if path.suffix in {".py", ".html"}:
                shutil.copy(path, target)
        shutil.copy("LICENSE", root)
        shutil.copy(target / "__main__.py", root)
        zipapp.create_archive(root, out / "greenflip.pyz", compressed=True)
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
