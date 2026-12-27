# Execution and privacy

Greenflip is for trusted repositories and interpreters. A test run executes arbitrary Python from each revision and from the installed environment. A temporary directory only separates project files. Processes retain the user's privileges, network access and most environment variables. Never run untrusted code with secrets or privileged CI tokens. Use an isolated VM with restricted networking and no credentials when evaluating outside code. A timeout limits the direct runner and, on POSIX, its process group. Detached descendants can survive.

Git paths are read from committed trees. Symlinks, submodules, some nonportable names and colliding paths are rejected. No LFS fetch, filters, virtual environment creation, build, database reset, dependency installation or checkout occurs. Large repositories can consume substantial temporary space. Tests that rely on Git metadata, installed packages shadowing the target, nested services or generated files may behave differently.

Python runs with isolated startup flags and the temporary source roots added. Pytest plugin autoload is disabled. Configuration and explicit plugins can still affect outcomes. unittest uses method IDs and aggregates subtests. Expected failures are treated as skips. Pytest treats assertion failures and explicit pytest.fail calls in the call phase as failures. Unexpected exceptions and collection failures are incomplete. Test-authored skips, dynamically generated IDs and test code that fabricates results require human review.

No telemetry is collected by Greenflip. Report files include commit IDs, changed paths, test IDs, runtimes and outcomes. Test IDs can include parameter values. Inspect reports before sharing. Raw stdout and tracebacks are discarded. Re-run a problematic test in a trusted environment to investigate it.

Report problems through GitHub with a minimal synthetic reproduction. Do not paste credentials, proprietary code or sensitive test names.
