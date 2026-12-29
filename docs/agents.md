# Use during code review

## GitHub Actions

The composite action runs the source scan. It reads committed tests via Git and writes a Markdown job summary. It needs Git and Python 3.9+ on the runner. Use a trusted version of the action and a read-only token.

```yaml
name: Review Python test changes
on: pull_request
permissions:
  contents: read
jobs:
  assertions:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: VoidAim/greenflip@v0.2.0
        id: source
        with:
          base: ${{ github.event.pull_request.base.sha }}
          head: ${{ github.event.pull_request.head.sha }}
          tests: tests
          fail-on-review: 'false'
```

For a tighter supply chain, pin Greenflip to the full commit from the [release](https://github.com/VoidAim/greenflip/releases/tag/v0.2.0). Use `pull_request` on an ephemeral runner without secrets. Never grant a PR write permissions or run a local action from the PR checkout with elevated credentials. Avoid `pull_request_target` for this workflow.

The two inputs are **full commit SHAs**. The sample compares the exact base tip and proposed head. If the base advanced, this can include unrelated changes. For a branch-only comparison, compute `git merge-base` for those two SHAs in a trusted workflow step and pass the result as `base`. Both revisions must be available locally. The test directory is relative to the repository root.

- `steps.source.outputs.status` is `no-findings`, `review` or `incomplete`.
- `findings` and `checked-files` are counts. Preflight failures leave them blank.
- A review is advisory by default. Set `fail-on-review: 'true'` to fail the step for review signals. Incomplete scans always fail.
- Job summaries show up to 15 items per category, with a separate size cap. To inspect all items, repeat the command locally with the same SHAs and directory. The action does not post PR comments or upload artifacts.

## Local review

Run the scanner from a trusted Greenflip checkout outside the target repository.

```sh
python3 -m greenflip scan origin/main HEAD --repo ../project --tests tests --format json
```

For a coding assistant, request this first.

> Inspect the two committed test trees using Greenflip scan. Report both SHAs, skipped files, changed checks, and possible moves. For each alert, compare the old and proposed contract. Look for a counterexample and a replacement test elsewhere. Keep source private. Do not execute the project or edit tests.

After reviewing the code, use `compare` only if both revisions, interpreter and environment are trusted. An example instruction follows.

> Run greenflip compare origin/main HEAD --tests tests --runner pytest --repeat 2 --out review-001. Report both resolved SHAs, the four cell totals and the exact IDs that flipped, vanished or stopped running. Explain whether the requirements authorize any broken expectations. Report the source findings separately. Preserve incomplete results and ask before publishing a report.

## Machine-readable results

Check the process exit as well as the report. A preflight failure can exit 2 before producing JSON. Schema 1 adds `assertions` to both modes in 0.2.0. It includes file counts, paired test definitions, `findings`, `moves` and `skipped`. A scan has `kind: "scan"` and no runtime fields.

For `compare`, `matrix` holds the runtime verdict. The first letter of each cell is code, the second tests. B means base and H means head. `rows[].states` uses BB, BH, HB, HH order. An ID may have several tags. `runs` contains each attempt's exit, elapsed milliseconds, problem and case map. Review the top-level `status` and `exit` for the overall result. Static names are source identifiers and may differ from parameterized runtime IDs.

[Limits and security](../SECURITY.md) · [100-change replay](replays/scan.md)
