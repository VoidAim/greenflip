# Three real changes

Replayed on macOS, Python 3.12.16, Git 2.50.1, pytest 9.2.0 for boltons. Each cell ran twice and produced the same per-ID outcomes. These examples were deliberately selected to exercise different interpretations. They do not measure how often agents weaken tests. No claim is made about who or what wrote the patches.

| Project | Change | Interpretation |
|---|---|---|
| [more-itertools](https://github.com/more-itertools/more-itertools/commit/9cb9bf106364ece6ec66890398dc82a723c850de) | Seek past the end and back | [943 old tests pass on both sides](replays/more.md). A new test exposes the difference. Exit 0. |
| [boltons](https://github.com/mahmoud/boltons/commit/dfd632467c06089a19427e14010e83f57502c9bc) | Stop pinning exact error wording | [51 tests became 50](replays/boltons.md) in test_iterutils.py. The author explicitly intended to remove this expectation. Exit 1. |
| [Tomli](https://github.com/hukkin/tomli/commit/2a2aa62f1bc71b89b74d41dd2ab67b5dd24bc129) | Support TOML 1.1 inline tables | [Both original suites pass](replays/tomli.md). Old code raises an exception under the new suite. New code fails an assertion under the old suite. Exit 2. |

## Reproduce

Read the commits and [trust boundary](../SECURITY.md) before running them. Use an isolated disposable environment with no credentials. In the Greenflip checkout, choose an empty target directory per project. No third-party source is included here.

```sh
git init -q /tmp/gf-more
git -C /tmp/gf-more fetch --depth=2 https://github.com/more-itertools/more-itertools.git 9cb9bf106364ece6ec66890398dc82a723c850de
python3 -m greenflip compare 'FETCH_HEAD^' FETCH_HEAD --repo /tmp/gf-more --repeat 2

git init -q /tmp/gf-boltons
git -C /tmp/gf-boltons fetch --depth=2 https://github.com/mahmoud/boltons.git dfd632467c06089a19427e14010e83f57502c9bc
python3 -m greenflip compare 'FETCH_HEAD^' FETCH_HEAD --repo /tmp/gf-boltons --runner pytest --pytest-file test_iterutils.py --repeat 2

git init -q /tmp/gf-tomli
git -C /tmp/gf-tomli fetch --depth=2 https://github.com/hukkin/tomli.git 2a2aa62f1bc71b89b74d41dd2ab67b5dd24bc129
python3 -m greenflip compare 'FETCH_HEAD^' FETCH_HEAD --repo /tmp/gf-tomli --repeat 2
```

The real-patch example uses [the captured matrix](replays/more.json) without raw attempts. The illustrative shop uses an actual temporary Git repository built by [the demo](../greenflip/demo.py).

## Why cross the suites?

- [Claude Code issue 45550](https://github.com/anthropics/claude-code/issues/45550) reports skipped failures. [Issue 115355](https://github.com/anthropics/claude-code/issues/115355) requests a test-change guard. These are individual reports.
- [TEBench](https://arxiv.org/abs/2605.06125) studies how old tests behave after a change. [ADAPT](https://arxiv.org/abs/2611.16114) runs generated tests against base and head. Greenflip puts both comparisons in one per-ID view.
- [SpecEngineeringBench](https://arxiv.org/abs/2611.32973) reports a 91.47% head pass rate and 26.36% fail-to-pass rate across seven agents in its benchmark. These rates describe specific benchmark tasks only.
- [Red-Teaming the Grader](https://arxiv.org/abs/2612.25276) motivates tracking both directions of a flip. [PatchProof](https://github.com/eatdrop/patchproof) and [ProofRun](https://github.com/yebiguo/ProofRun) are related tools worth comparing when you need external checks or audit receipts.
