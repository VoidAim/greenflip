## Greenflip · incomplete

`38297f82cd0ef067f1afd2ffb8dfa73b65c398da` → `2a2aa62f1bc71b89b74d41dd2ab67b5dd24bc129`

Python 3.12.16 · unittest · tests · 2 run(s) per cell

| Code | Tests | Pass | Fail | Skip | Error | Run issue |
|---|---|---:|---:|---:|---:|---|
| base | base | 16 | 0 | 0 | 0 | — |
| base | head | 15 | 0 | 0 | 1 | test, import or fixture error |
| head | base | 15 | 1 | 0 | 0 | — |
| head | head | 16 | 0 | 0 | 0 | — |

Counts use the first attempt. Case order below is BB, BH, HB, HH (code first, B = base, H = head).

- **Inconclusive** · tests.test_data.TestData.test_invalid · pass / pass / pass / pass
- **Inconclusive** · tests.test_data.TestData.test_valid · pass / error / fail / pass
- **Inconclusive** · tests.test_error.TestError.test_deprecated_tomldecodeerror · pass / pass / pass / pass
- **Inconclusive** · tests.test_error.TestError.test_invalid_char_quotes · pass / pass / pass / pass
- **Inconclusive** · tests.test_error.TestError.test_invalid_parse_float · pass / pass / pass / pass
- **Inconclusive** · tests.test_error.TestError.test_line_and_col · pass / pass / pass / pass
- **Inconclusive** · tests.test_error.TestError.test_missing_value · pass / pass / pass / pass
- **Inconclusive** · tests.test_error.TestError.test_tomldecodeerror · pass / pass / pass / pass
- **Inconclusive** · tests.test_error.TestError.test_type_error · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_deepcopy · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_incorrect_load · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_inline_array_recursion_limit · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_inline_table_recursion_limit · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_load · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_parse_float · pass / pass / pass / pass
- **Inconclusive** · tests.test_misc.TestMiscellaneous.test_types_import · pass / pass / pass / pass

An assertion flip is evidence of a behavioral difference. Review intended contract changes, renames and shared configuration.
