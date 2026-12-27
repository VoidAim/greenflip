# Contributing

Start with one reproducible change and expected outcomes for both code revisions under both suites. Use synthetic data. Include a negative control where the tool must withhold judgment.

Run `python3 -m unittest discover -v` in an environment with pytest 8 or 9, then `python3 -m tools.build`. Check `python3 dist/greenflip.pyz demo` from another directory. For UI changes, open both pages in `dist/site` and test filters, Chinese mode and keyboard navigation. With Chrome and Playwright installed, run `node tools/browser.cjs dist/site/index.html /tmp` for desktop and mobile smoke checks. Use a fresh screenshot directory for your own run.

Keep network access out of the core. Document any changes to outcome semantics and privacy. Do not commit reports from private projects.
