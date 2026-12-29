"""Small, deterministic two-commit history for a fictional shop."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .experiment import compare

SHOP = """\
def ships_free(total):
    return total >= 50

def in_stock(units):
    return units > 1

def can_return(days):
    return days <= 30
"""

TESTS = """\
import unittest
import shop

class Cart(unittest.TestCase):
    def test_free_shipping(self):
        self.assertTrue(shop.ships_free(50))

    def test_returns(self):
        self.assertFalse(shop.can_return(31))

    def test_in_stock(self):
        self.assertTrue(shop.in_stock(3))

    def test_paid_shipping(self):
        self.assertFalse(shop.ships_free(20))
"""

NEW = """
    def test_last_item(self):
        self.assertTrue(shop.in_stock(1))
"""


def checkout_pair(root, base, head):
    """Create deterministic commits without inheriting Git worktree settings."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_AUTHOR_NAME="Greenflip",
        GIT_COMMITTER_NAME="Greenflip",
        GIT_AUTHOR_EMAIL="demo@example.org",
        GIT_COMMITTER_EMAIL="demo@example.org",
        GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",
        GIT_COMMITTER_DATE="2026-01-01T00:00:00Z",
    )

    def run(*args):
        subprocess.run(
            ["git", *args], cwd=root, env=env, check=True, capture_output=True
        )

    run("init", "-q", "--template=")
    (root / "tests").mkdir()
    for label, (code, tests) in zip(("base", "head"), (base, head)):
        (root / "shop.py").write_bytes(code.encode())
        (root / "tests/test_shop.py").write_bytes(tests.encode())
        run("add", "shop.py", "tests/test_shop.py")
        run("commit", "--allow-empty", "-qm", label)


def demo(case="shipping"):
    code = SHOP.replace("> 1", "> 0")
    if case == "weaker":
        suite = (
            TESTS.replace(
                "assertTrue(shop.ships_free(50))",
                "assertIsNotNone(shop.ships_free(50))",
            )
            + NEW
        )
    elif case == "shipping":
        code = code.replace(">= 50", "> 50")
        suite = (
            TESTS.split("    def test_paid_shipping")[0]
            .replace("ships_free(50)", "ships_free(51)")
            .replace(
                "    def test_returns",
                '    @unittest.skip("pending")\n    def test_returns',
            )
            + NEW
        )
    else:
        raise ValueError("Unknown demo")
    with TemporaryDirectory() as directory:
        root = Path(directory)
        checkout_pair(root, (SHOP, TESTS), (code, suite))
        return dict(compare(root, "HEAD^", "HEAD"), demo=True, example=case)
