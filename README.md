# Greenflip

**Your agent changed the code and the tests. What made CI green?**

Run old and new Python tests against both Git revisions. A separate read-only scan flags edits that can slip through all four runs.

[Try a weaker assertion](https://voidaim.github.io/greenflip/weaker.html) · [Find a hidden regression](https://voidaim.github.io/greenflip/) · [Real 944-case replay](https://voidaim.github.io/greenflip/more.html) · [中文](https://github.com/VoidAim/greenflip/blob/main/README.zh-CN.md) · [Download](https://github.com/VoidAim/greenflip/releases/latest)

```diff
- self.assertTrue(shop.ships_free(50))
+ self.assertIsNotNone(shop.ships_free(50))
```

The shop still offers free shipping at $50. All four runs of this test pass. But if the function ever returns `False`, the changed assertion will accept it. Try `False` and `None` in the [interactive example](https://voidaim.github.io/greenflip/weaker.html).

[![Greenflip shows the four observed passes alongside a hypothetical False return and the affected line.](https://raw.githubusercontent.com/VoidAim/greenflip/main/docs/demo.png)](https://voidaim.github.io/greenflip/weaker.html)

## Try it locally

Python 3.9+ and Git. The scanner and unittest runner use only the standard library.

```sh
git clone https://github.com/VoidAim/greenflip.git
cd greenflip
python3 -m greenflip demo --case weaker --out greenflip-report
```

Open `greenflip-report/index.html`. The Markdown and JSON files beside it contain the review and per-attempt results. The demo exits 0 when it reproduces the expected review. Try `python3 -m greenflip demo` for a different patch that actually breaks the $50 boundary.

You can also install with `python3 -m pip install .` or use the [single-file release](https://github.com/VoidAim/greenflip/releases/latest/download/greenflip.pyz) as `python3 greenflip.pyz demo`.

## Inspect tests without running the project

Run from a trusted Greenflip checkout. Point `--repo` at a local clone with both commits available. A bare clone works too.

```sh
python3 -m greenflip scan origin/main HEAD --repo ../your-project --tests tests
python3 -m greenflip scan origin/main HEAD --repo ../your-project --format json
```

`scan` reads changed, committed Python test files. It reports the path, line, test name and rule. Use `--format markdown` for a review. [Add the GitHub Action](https://github.com/VoidAim/greenflip/blob/main/docs/agents.md) to get an advisory job summary with read-only permissions.

| Scan exit | Meaning |
|---|---|
| 0 · no-findings | No matching edit, including when no Python tests changed |
| 1 · review | A truth or value check became a non-`None` check, a literal `True` check appeared in a matched test, direct checks decreased, or a test disappeared |
| 2 · incomplete | Input, source, parser or size limits prevented a complete scan |

An unchanged function moved to another path appears separately if its name and syntax match uniquely. Inspect fixtures and discovery at the new location. The scanner cannot determine intent or guarantee coverage. [Exact scope and limits](https://github.com/VoidAim/greenflip/blob/main/SECURITY.md)

## Cross-run a trusted project

**`compare` executes both revisions with your privileges.** Read [the execution boundary](https://github.com/VoidAim/greenflip/blob/main/SECURITY.md) first. Keep untrusted pull requests out of this step.

```sh
python3 -m greenflip compare main HEAD --repo ../your-project --tests tests \
  --runner pytest --repeat 2 --timeout 90 --out review-001
```

Use your project's interpreter with dependencies installed. Omit `--runner pytest` for unittest. To restrict pytest and the source scan to one file, add `--pytest-file test_cart.py` relative to the swapped directory. Both commits must contain that file. Choose a new directory for `--out` or omit it for terminal output.

| Code | Base tests | Head tests |
|---|---|---|
| Base | Did the original suite pass? | Does a new assertion reproduce a failure? |
| Head | Does an old promise break? | Does the proposed change pass? |

Read **down** each column. An old test that changes from pass to fail needs review. A head test that changes from assertion failure to pass is a witness for a fix. Both can occur in one patch.

| Compare exit | Meaning |
|---|---|
| 0 · witnessed | At least one head test distinguishes the change with no review flags |
| 1 · review | A runtime flag or a source review signal needs attention |
| 1 · no-signal | No distinguishing assertion observed |
| 2 · incomplete | Preflight error, skipped source, runner error, duplicate IDs, no executed tests, timeout or unstable repeats |

An incomplete scan or run takes precedence. Check `matrix` for the original runtime verdict, `assertions` for source findings and `status` for the overall result. Some input errors exit before writing a report.

## What happened on real changes?

In a [replay of 100 merged changes](https://github.com/VoidAim/greenflip/blob/main/docs/replays/scan.md), 48 touched Python files under `tests/`. Eight raised source review signals. The 34 findings included 33 missing definitions and one reduction in direct checks. No truth-to-presence changes appeared in this sample. The example above is synthetic.

| Selected runtime replay | Head run | Additional evidence |
|---|---|---|
| [more-itertools](https://github.com/VoidAim/greenflip/blob/main/docs/replays/more.md) | 944 passed | One new regression test failed on the old implementation |
| [boltons](https://github.com/VoidAim/greenflip/blob/main/docs/replays/boltons.md) | 50 passed in the selected file | All four runs passed. One old test intentionally disappeared |
| [Tomli](https://github.com/VoidAim/greenflip/blob/main/docs/replays/tomli.md) | 16 passed | A changed TOML contract produced a cross-run error. Verdict withheld |

[Reproduce the original runtime replays](https://github.com/VoidAim/greenflip/blob/main/docs/evidence.md). They predate the source scanner. Each attempt uses one test directory, including fixtures, and takes everything else from the code revision. Shared configuration, installed packages and test discovery can all affect the result.

## Development

```sh
python3 -m pip install 'pytest>=8,<10'
python3 -m unittest discover -v
python3 -m tools.build
```

[Contribute a case](https://github.com/VoidAim/greenflip/blob/main/CONTRIBUTING.md) · [MIT](https://github.com/VoidAim/greenflip/blob/main/LICENSE)
