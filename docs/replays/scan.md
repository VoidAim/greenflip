# What does the scanner flag on ordinary Python changes?

We froze 100 merged pull requests across five projects before running `scan`. The question was how often each rule surfaces in this sample and whether its output is readable. No third-party code was checked out or executed.

| Project | Merged changes | Touched Python tests | Had matched tests | Changes with signals | Signals | Moves |
|---|---:|---:|---:|---:|---:|---:|
| python-attrs/attrs | 20 | 10 | 9 | 0 | 0 | 0 |
| pallets/click | 20 | 15 | 15 | 6 | 30 | 179 |
| pallets/flask | 20 | 12 | 12 | 2 | 4 | 0 |
| pydantic/pydantic | 20 | 10 | 9 | 0 | 0 | 0 |
| psf/requests | 20 | 1 | 1 | 0 | 0 | 0 |
| **Total** | **100** | **48** | **46** | **8** | **34** | **179** |

All 263 changed Python file paths in the selected test trees were inspected with CPython 3.12.16. No scan was incomplete. The scanner paired 5,544 same-path, same-name test definitions across the changes. A definition can be counted again in another change.

## Inspect the signals

Of 34 signals, 33 indicated a definition with checks was missing at the old path. One indicated fewer direct checks. None demonstrated the truth-to-presence edit in the [synthetic shop](https://voidaim.github.io/greenflip/weaker.html).

- [Click #3942](https://github.com/pallets/click/pull/3942) reorganized tests. The first run flagged 185 missing definitions. We revised the scanner after inspecting the sample. It now reports 170 of these separately as unique, syntactically identical moves and leaves 15 for review. Check the old and new fixtures before assuming the tests are equivalent.
- [Click #3851](https://github.com/pallets/click/pull/3851) reduced the direct checks in `test_multiple_envvar` from six to two. A new test definition starts partway through what had been one test. A smaller count in one function cannot tell us whether the project lost coverage.
- [Flask #5962](https://github.com/pallets/flask/pull/5962) explicitly removed a test. An author can intend a removal.

The published counts use the revised rules on the same sample. This is a development replay. We did not label correctness, measure CI results, infer intent or estimate precision, recall or costs.

## Sampling

On 2026-12-29 between 02:58 and 03:00 UTC, we queried GitHub GraphQL for each default branch with `pullRequests(first: 20, states: MERGED, baseRefName: $base, orderBy: {field: CREATED_AT, direction: DESC})`. The original query for encode/httpx returned zero rows. We substituted pydantic/pydantic before running the scanner, maintaining the same sample size and rule. Changes without any test edits stayed in the sample.

For each PR we used GitHub's reported `mergeCommit` and its first parent. A rebase can make this shorter than the entire PR. Merges from another branch can include unrelated work. The scope was `tests/` only and the sample was neither random nor independent. We scanned all changed `.py` files under that directory, regardless of pytest collection patterns.

## Reproduce with local Git objects

The [CSV manifest](scan.csv) pins the repositories, PR numbers, merge times, both Git object IDs, per-change counts and exit codes. `matched` counts paired definitions, `moves` counts unique matching moves and `warnings` counts review signals. The final three columns split the signals by rule family.

From the Greenflip checkout with Python 3.12 and Git, choose a new directory outside the checkout. Skip the downloads if you already have these bare clones.

```sh
repos="$(mktemp -d)"
for repo in python-attrs/attrs pallets/click pallets/flask pydantic/pydantic psf/requests
do
  git clone --bare --no-tags "https://github.com/$repo.git" "$repos/${repo##*/}.git"
done
python3 -m tools.replay_scan "$repos"
```

The [replay](../../tools/replay_scan.py) compares every row to the frozen counts and stops at the first mismatch. The repositories must still contain the objects. GitHub history changes or Python grammar differences can affect reproduction. To inspect one change, use `python3 -m greenflip scan BASE HEAD --repo "$repos/click.git" --format json` with both IDs from that row.
