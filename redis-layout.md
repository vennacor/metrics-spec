# Redis layout

## How numbers are written

Every number a library turns into text for Redis has one spelling: bucket
bounds and sample values.
[`fixtures/numbers.json`](fixtures/numbers.json) holds `[number, text]` pairs
that every library must reproduce.

- The text is the shortest that reads back as the same double. If several are
  equally short, it is the one closest to the double's exact value:
  `1.0000000000000002`, not `1.0000000000000003`. If two are equally close, it is
  the one whose last digit is even: `1125899906842624.2`, not
  `1125899906842624.3`. Not every language's default formatter does this; Rust's
  `{}` rounds the second example up.
- Whole numbers have no `.0`: `1`, not `1.0`.
- `-0.0` is `0`.
- Values below 1e-4 in size, other than zero, and values from 1e17 up in size
  use an exponent: `1.0e-7`, `1.0e+17`. The mantissa always has a decimal point,
  the `e` is lower case, the sign is always written and the exponent has no
  leading zeros. Everything between is written out: `0.0001`,
  `99999999999999980`.
- Bounds are raw JSON numbers, not strings, in histogram field names
  (`{"b":2.5,"labelValues":[]}`) and in the `buckets` list of `__meta`. The one
  exception is the field of the last bucket, whose `b` is the string `"+Inf"`.
- Readers accept no other spelling of a bound.

Totals that Redis increments with `HINCRBYFLOAT` are spelled by Redis. A library
controls the increment it sends, not the stored total.
