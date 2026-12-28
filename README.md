# Greenflip

**Your agent changed the code and the tests. Which one made CI green?**

Run both test suites against both Git revisions. See exactly which assertions separate the two implementations, which old expectations broke, and which test IDs disappeared.

[Try the interactive demo](https://voidaim.github.io/greenflip/) · [Real 944-case replay](https://voidaim.github.io/greenflip/more.html) · [中文指南](README.zh-CN.md) · [Download](https://github.com/VoidAim/greenflip/releases/latest)

[![Greenflip showing the free shipping test passing three ways and failing on new code with the old test](docs/demo.png)](https://voidaim.github.io/greenflip/)

The demo patch fixes a stock check and quietly moves free shipping from $50 to $51. The new suite passes. Run the old test against the new code and the missing boundary becomes visible.

## Try it in a minute

Python 3.9+ and Git. No service, API key or runtime dependency for unittest.

```sh
git clone https://github.com/VoidAim/greenflip.git
cd greenflip
python3 -m greenflip demo --out greenflip-report
```

Open `greenflip-report/index.html` locally. Pick `test_last_item`, switch to `test_free_shipping`, then click **Show totals**. The same directory contains a Markdown review and machine-readable JSON with every attempt. The demo exits 0 when it reproduces the expected review.

## Review a trusted repository

**Both commits execute with your privileges.** Read [the trust boundary](SECURITY.md) first. Use a disposable environment without secrets for external code. Never point this at arbitrary pull requests in a privileged job.

```sh
# Run from the Greenflip checkout, with your project's dependencies installed.
python3 -m greenflip compare main HEAD --repo ../your-project --tests tests \
  --runner pytest --repeat 2 --timeout 90 --out review-001
```

Use the same Python interpreter as your target project. For pytest, install pytest in that environment. For unittest, omit `--runner pytest`. To narrow pytest discovery, add `--pytest-file test_cart.py` relative to the swapped directory. Both refs must contain that file. Supply a fresh output path. Omit `--out` for terminal only.

You can also install from this checkout with `python3 -m pip install .`, or use the [single-file release](https://github.com/VoidAim/greenflip/releases/latest/download/greenflip.pyz) as `python3 greenflip.pyz demo`. Review [agent integration](docs/agents.md) for an example.

## Read the two columns

| Code | Base tests | Head tests |
|---|---|---|
| Base | Did the original suite pass? | Does a new assertion reproduce a failure? |
| Head | Does an old promise break? | Does the proposed change pass? |

For each test ID, read **down**. An old test that switches from pass to fail is a review signal. A head test that switches from assertion failure to pass is a witness. Both can be true. A deliberate contract migration can look exactly like a regression.

| Compare exit | Meaning |
|---|---|
| 0 · witnessed | At least one head assertion flips from fail to pass with no review flags |
| 1 · review | Old behavior breaks, base or head fails, an ID disappears, a test becomes skipped, or discovery changes |
| 1 · no-signal | No distinguishing assertion was observed |
| 2 · incomplete | Invalid input, execution error, duplicate IDs, no executed tests, timeout or inconsistent repeats |

The status is conservative. A single incomplete cell suppresses conclusions across the matrix. A preflight failure may exit before a report is written.

## Field notes

| Real change | What the normal head run showed | Additional evidence |
|---|---|---|
| [more-itertools](docs/replays/more.md) | 944 passed | One new regression test failed on the old implementation |
| [boltons](docs/replays/boltons.md) | 50 passed in the selected file | All four runs passed. One old test intentionally disappeared |
| [Tomli](docs/replays/tomli.md) | 16 passed | A changed TOML contract produced a cross-run error. Verdict withheld |

[Reproduce the runs and inspect the research](docs/evidence.md). These are selected examples, not an accuracy estimate.

## Boundaries

Only committed Git blobs participate. Each attempt gets a fresh temporary tree. Greenflip swaps one test directory, including its fixtures. Everything else follows the code revision, including project configuration, other tests, build inputs and shared helpers. Both revisions use your current interpreter and installed dependencies. Check imports and configuration when interpreting a flip.

This measures observed test outcomes. It cannot detect every weakened assertion, infer requirements, assess intent, run missing services or validate an unrelated working tree. A rename may look like a removal. Test IDs and paths can be sensitive. See [limitations and security](SECURITY.md).

## Development

```sh
python3 -m pip install 'pytest>=8,<10'
python3 -m unittest discover -v
python3 -m tools.build
```

[Contribute a case](CONTRIBUTING.md) · [MIT](LICENSE)
