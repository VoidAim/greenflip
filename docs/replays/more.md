## Greenflip · witnessed

`38a26e64cb4527d8130cc1c64bb182cd3841946e` → `9cb9bf106364ece6ec66890398dc82a723c850de`

Python 3.12.16 · unittest · tests · 2 run(s) per cell

| Code | Tests | Pass | Fail | Skip | Error | Run issue |
|---|---|---:|---:|---:|---:|---|
| base | base | 943 | 0 | 0 | 0 | — |
| base | head | 943 | 1 | 0 | 0 | — |
| head | base | 943 | 0 | 0 | 0 | — |
| head | head | 944 | 0 | 0 | 0 | — |

Counts use the first attempt. Case order below is BB, BH, HB, HH (code first, B = base, H = head).

- **Fix witness** · tests.test_more.SeekableTest.test_relative_seek_past_end · missing / fail / missing / pass

An assertion flip is evidence of a behavioral difference. Review intended contract changes, renames and shared configuration.
