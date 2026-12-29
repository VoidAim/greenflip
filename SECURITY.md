# Execution and privacy

## Static inspection

Run `scan` from a trusted installation or a separate trusted Greenflip checkout. Running `python -m` from an untrusted checkout can import a local module with the same name before the scanner starts. Use trusted local Git configuration, Git binaries and Python. The action uses isolated Python startup and imports Greenflip from the action directory. Use read-only credentials on an ephemeral runner. [Example workflow](docs/agents.md)

`scan` reads the selected tree and blobs with Git. It does not check out, import or execute the target code. It expects regular, committed `.py` files in a single test directory, UTF-8 with an optional BOM and syntax supported by the running Python. A Python symlink is rejected. Other fixtures and submodules are never followed. An incomplete clone can require Git object retrieval. Use a full clone for offline work.

- Up to 200 changed Python files, 512 KiB per blob, 8 MiB of source across both revisions and five seconds of parser time per changed path. Enumeration and Git object access are outside these parser limits. A subprocess contains common parser failures. Use normal runner memory and time limits for large or untrusted inputs.
- Only directly defined module and class functions starting with `test` are matched by path and qualified name. Duplicate names and unsupported syntax can lead to an incomplete scan. Names over 1,024 characters are unsupported. A unique same-name, same-AST move is recorded separately. Imports, fixtures, discovery or enclosing class state can still change.
- The rules count direct `assert` statements and standalone `self.assert*` calls, including within control flow. They match selected truth and equality checks against the same syntax in new non-`None` checks. They flag a new literal `True` in matched tests, fewer checks and removed definitions that contained checks. Nested definitions, custom helpers, generated tests, control-flow reachability and most value edits are outside this model.
- Targets are counted per occurrence, including positional and named unittest operands. When a test reuses a variable, the scanner first aligns unchanged statements at matching lines, then identical statements at other lines. If several similar checks change together, line pairing can be ambiguous. Inspect the entire test.
- Output includes test names and relative paths, check counts and line numbers. CI summaries can be public. No assertion expressions or file bodies are copied into the report. Inspect identifiers, paths and command errors before sharing them.

## Trusted execution

A `compare` test run executes arbitrary Python from each revision and from the installed environment. A temporary directory only separates project files. Processes retain the user's privileges, network access and most environment variables. Never run untrusted code with secrets or privileged CI tokens. Use an isolated VM with restricted networking and no credentials when evaluating outside code. A timeout limits the direct runner and, on POSIX, its process group. Detached descendants can survive.

Git paths are read from committed trees. Symlinks, submodules, some nonportable names and colliding paths are rejected. No LFS fetch, filters, virtual environment creation, build, database reset, dependency installation or checkout occurs. Large repositories can consume substantial temporary space. Tests that rely on Git metadata, installed packages shadowing the target, nested services or generated files may behave differently.

Python runs with isolated startup flags and the temporary source roots added. Pytest plugin autoload is disabled. Configuration and explicit plugins can still affect outcomes. unittest uses method IDs and aggregates subtests. Expected failures are treated as skips. Pytest treats assertion failures and explicit pytest.fail calls in the call phase as failures. Unexpected exceptions and collection failures are incomplete. Test-authored skips, dynamically generated IDs and test code that fabricates results require human review.

## Privacy and reporting

No telemetry is collected by Greenflip. Report files include commit IDs, changed paths, test IDs, runtimes and outcomes. Test IDs can include parameter values. Inspect reports before sharing. Raw stdout and tracebacks are discarded. Re-run a problematic test in a trusted environment to investigate it.

Report problems through GitHub with a minimal synthetic reproduction. Do not paste credentials, proprietary code or sensitive test names.
