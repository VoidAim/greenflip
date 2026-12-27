"""Materialize raw commit blobs. Never switch branches or apply working-tree filters."""

import os
import re
import subprocess
from dataclasses import dataclass


class InputError(ValueError):
    pass


def git_env():
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, check=False, env=git_env()
    )
    if result.returncode:
        raise InputError(result.stderr.decode(errors="replace").strip())
    return result.stdout


def resolve(repo, rev):
    return (
        git(repo, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}")
        .strip()
        .decode("ascii")
    )


def validate(path):
    if (
        not path
        or "\\" in path
        or ":" in path
        or any(p.lower() in ("", ".", "..", ".git") for p in path.split("/"))
        or any(ord(c) < 32 or ord(c) == 127 for c in path)
    ):
        raise InputError(f"Unsafe or unsupported repository path {path!r}")
    return path


@dataclass(frozen=True)
class Blob:
    oid: str
    executable: bool


def manifest(repo, sha):
    tree = {}
    for record in git(repo, "ls-tree", "-rz", "--full-tree", sha).split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        path = validate(name.decode())
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise InputError(f"Symlinks and submodules are unsupported ({path})")
        tree[path] = Blob(oid, mode == "100755")
    return tree


def partition(tree, tests):
    code, suite = {}, {}
    for path, blob in tree.items():
        (suite if path.startswith(tests + "/") else code)[path] = blob
    return code, suite


def materialize(repo, tree, root):
    """Use one cat-file process per cell. Exclusive creation catches case aliases."""
    with subprocess.Popen(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=git_env(),
    ) as proc:
        try:
            for path, blob in tree.items():
                proc.stdin.write((blob.oid + "\n").encode("ascii"))
                proc.stdin.flush()
                header = proc.stdout.readline().decode("ascii")
                if not re.fullmatch(blob.oid + r" blob [0-9]+\n", header):
                    raise InputError(f"Cannot read Git blob for {path}")
                left = int(header.split()[-1])
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as target:
                    while left:
                        chunk = proc.stdout.read(min(left, 1024 * 1024))
                        if not chunk:
                            raise InputError(f"Incomplete Git blob for {path}")
                        target.write(chunk)
                        left -= len(chunk)
                if proc.stdout.read(1) != b"\n":
                    raise InputError("Malformed cat-file output")
                if blob.executable:
                    dest.chmod(0o755)
        finally:
            proc.stdin.close()
            proc.stdout.close()
        if proc.wait():
            raise InputError("git cat-file failed")
