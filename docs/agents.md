# Use during code review

After reviewing the two revisions and choosing a safe interpreter, give a coding assistant this instruction. Replace the refs and directory for your project.

> Run greenflip compare origin/main HEAD --tests tests --runner pytest --repeat 2 --out review-001. Use the existing environment. Report both resolved SHAs, the four cell totals and the exact IDs that flipped, vanished or stopped running. Explain whether requirements authorize each old test break. Preserve incomplete findings. Do not edit tests to change the verdict. Ask before publishing a report.

For automation, read `report.json` with schema 1. The first letter of each cell is code, the second tests. B means base and H means head. `rows[].states` uses BB, BH, HB, HH order. An ID may have multiple tags. `runs` contains each attempt's exit, elapsed milliseconds, problem and case map. A comparison can be incomplete without creating a file, so check the process exit as well.
