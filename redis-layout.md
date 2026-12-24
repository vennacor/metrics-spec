# Redis layout

This is layout version 1: every key, field and value that php-metrics writes to
Redis. django-metrics shares these keys and adds some of its own, listed at the
end.

## Layout version

`{p}layout` is a string that holds `1`. A store without it has version 1.

- Every successful write and `replace()` sets it if it is missing. A refused
  write sets nothing.
- If it holds anything else, or is not a string, the store is refused. A write
  and a `replace()` change nothing and report an error. Rendering, `prune()` and
  `forget()` throw. Collecting throws in php-metrics. In django-metrics the
  command `metrics collect` fails, and `metrics.collect()` logs the error and
  pauses recording. `wipe()` still works and removes the key.
- `wipe()` finds metrics through the index sets, so it deletes only what they
  list. A later version must keep the index sets and the key names on this page,
  so that an older library can still delete its metrics. A layout that needs
  other keys must use another prefix.
- `wipe()` in one library can leave the keys that only another library writes. See
  [the last section](#keys-and-fields-only-django-metrics-writes). After a
  `forget()` or `wipe()` in php-metrics, a histogram made again under the same
  name can show an old exemplar in django-metrics.
- Writes check the version in the same script as the write. `prune()` and
  `forget()` check it once at the start, so a store changes version only after
  its old workers have stopped.
- django-metrics 0.2.0 and older do not write or check this key, and write some
  label text and bucket bounds differently from this page.

## Prefix

Every `{` and `}` is removed from the configured prefix. An empty result becomes
`metrics`. The result is wrapped in braces: `{p}` below, so the default is
`{metrics:}`. The braces are a cluster hash tag, so all keys of one prefix are in
one slot. A prefix set on the Redis client itself comes before all of this.

## Keys

`{name}` is the full metric name, `namespace_name`. The metric hashes have a
colon after the prefix. The other keys do not.

| Key | Type | Content |
| --- | --- | --- |
| `{p}layout` | string | The layout version, `1` |
| `{p}:counter:{name}` | hash | `__meta` and one field per series |
| `{p}:gauge:{name}` | hash | `__meta` and one field per series |
| `{p}:histogram:{name}` | hash | `__meta`, bucket fields and sum fields |
| `{p}counter_METRIC_KEYS` | set | Keys of the counter hashes, as Redis holds them, with any client prefix |
| `{p}gauge_METRIC_KEYS` | set | The same for gauges |
| `{p}histogram_METRIC_KEYS` | set | The same for histograms |
| `{p}series:{name}` | sorted set | One member per label combination. The score is the last write in Unix seconds |
| `{p}otlp_start` | string | Written by laravel-metrics, not by php-metrics. `wipe()` deletes it |

No key has a TTL. `{p}series:{name}` is one set per name, shared by the types.
One name with two types is outside the contract.

## Hash fields

| Type | Field | Value |
| --- | --- | --- |
| counter, gauge | The label values, `["a","b"]`, or `[]` | A number |
| histogram bucket | `{"b":0.5,"labelValues":["a"]}` | The count in this bucket only, not cumulative |
| histogram, last bucket | `{"b":"+Inf","labelValues":["a"]}` | The count above the highest bound |
| histogram sum | `{"b":"sum","labelValues":["a"]}` | The sum of the observations |
| all | `__meta` | JSON, below |

An observation goes to the first bound with `value <= bound`. A bucket field
exists only after it receives a value. The total count is not stored: it is the
last cumulative bucket.

The `series:` member is the plain label array, `["a"]`, for histograms too.

## `__meta`

A JSON object with these members:

| Member | Content |
| --- | --- |
| `name` | The full metric name |
| `help` | The help text, already escaped for the text format: `\` as `\\`, a newline as `\n`. Invalid UTF-8 is replaced |
| `type` | `counter`, `gauge` or `histogram` |
| `labelNames` | The metric's own labels in declared order, then the default labels |
| `buckets` | Histograms only: the bounds as numbers, without `+Inf` |

- The first `__meta` stays until `forget()`, `wipe()` or a `prune()` that
  removes the last series. In php-metrics only `replace()` rewrites it. In
  django-metrics a gauge that is replaced as a whole rewrites it, and a write can
  change its `expires`.
- A write whose `labelNames` or `buckets` differ from the stored ones is refused
  and changes nothing. Bounds are compared as numbers. Other members are not
  compared.
- In a stored `__meta`, a `null` `labelNames` or `buckets` counts as absent, and
  absent counts as an empty list. Writers leave `buckets` out for counters and
  gauges.

## Text of fields and members

Label values are listed in the order of `labelNames`. A value is turned into
text like this:

1. A boolean becomes `true` or `false`, a null becomes the empty string, and a
   PHP backed enum becomes its value.
2. Anything else is cast to a string.
3. Invalid UTF-8 is replaced with `?`: one for a character that is cut short
   (`E2 82`), one for each other invalid byte (`C0 AF` gives two, `ED A0 80`
   three). PHP takes the replacement from `mb_substitute_character`, whose
   default is `?`. Keep the default.
4. The result is cut to 200 code points. Two values with the same first 200
   code points are one series.

Each lone surrogate in a Python string counts as invalid UTF-8 and becomes one `?`,
so a cut character can become more than one. A library must never write a lone
surrogate as an escape like `\udcff`: PHP cannot decode it, so php-metrics would
stop the whole scrape with an error.

Integers keep every digit. The text of a float depends on the language and its
settings: PHP casts `1.0` to `1` and uses the number of significant digits in its
`precision` setting, 14 by default, while django-metrics writes it as a
[number](#how-numbers-are-written). Pass float label values as strings.

The arrays and objects in field names, members and `__meta` are JSON without
spaces. Strings in them are escaped like this:

- `"`, `\` and `/` are written `\"`, `\\` and `\/`.
- Backspace, tab, line feed, form feed and carriage return are written `\b`,
  `\t`, `\n`, `\f` and `\r`.
- Other characters below U+0020 and all non-ASCII characters are written
  `\uXXXX` with lower case hex digits, as a surrogate pair above U+FFFF.
- All other ASCII is written raw, DEL included.

## How numbers are written

Every finite number a library turns into text for Redis has one spelling: bucket
bounds and sample values. Numbers are IEEE 754 doubles.
[`fixtures/numbers.json`](fixtures/numbers.json) holds `[number, text]` pairs
that every library must reproduce.

- The digits are chosen first. They are the fewest significant digits that read
  back as the same double, where reading rounds to the nearest double and an
  exact tie to the even one: `1.0e+23` is the double just below 10^23. If
  several choices have that many digits, take the one closest to the double's
  exact value: `1.0000000000000002`, not `1.0000000000000003`. If two are
  equally close, take the one whose last significant digit is even:
  `1125899906842624.2`, not `1125899906842624.3`. Not every language's default
  formatter does this; Rust's `{}` rounds the second example up.
- The rules below then format those digits. A zero they add is not a significant
  digit: `99999999999999980` has 16 and `5.0e-324` has one.
- Whole numbers written without an exponent have no `.0`: `1`, not `1.0`.
- `-0.0` is `0`.
- Values below 1e-4 in size, other than zero, and values from 1e17 up in size
  use an exponent: `1.0e-7`, `1.0e+17`. The mantissa always has a decimal point,
  the `e` is lower case, the sign is always written and the exponent has no
  leading zeros. Everything between is written out: `0.0001`,
  `99999999999999980`.
- Bounds are raw JSON numbers, not strings, in histogram field names
  (`{"b":2.5,"labelValues":[]}`) and in the `buckets` list of `__meta`. The one
  exception is the field of the last bucket, whose `b` is the string `"+Inf"`.
- Readers decode each bound in `__meta`, spell it by these rules and look for
  histogram fields with that text. A field that spells its bound another way is
  not counted, even if `__meta` spells it the same way: with `[1.0]` in `__meta`,
  a field with `"b":1` is counted and one with `"b":1.0` is not.

Totals that Redis increments with `HINCRBYFLOAT` are spelled by Redis. A library
controls the increment it sends, not the stored total.

## Operations

Each script is atomic. An operation with several steps is not.

**Write** (increment, set, observe) is one script:

1. Check the layout version.
2. Compare `labelNames` and `buckets` with the stored `__meta`.
3. Check the series limit. A new combination is refused when `series:{name}`
   already holds as many members as the limit. A limit of 0 means no limit.
4. Set the score in `series:{name}`, change the hash, add `__meta` if it is
   missing, add the hash to its index set and set the layout key.

**`replace()`** (gauges only) is one script. It checks the layout version,
deletes the hash, writes the new `__meta` and rows, adds the hash to the index
set and sets the layout key. It does not compare labels, apply the limit or touch
`series:{name}`. An empty `replace()` keeps `__meta`, so its labels still apply
until `forget()`, `wipe()` or another `replace()`.

**Rendering** reads the three index sets and then each hash. Families are sorted
by name. A hash without `__meta` is skipped. A histogram field whose bound is not
spelled by the rules in [How numbers are written](#how-numbers-are-written) is
not counted. A field that is not valid JSON stops the
scrape with an error. Each hash is read at one moment, the whole scrape is not.
The order of series in the scrape is not part of the contract.

**`prune()`** removes the series in `series:{name}` whose score is older than the
window, and their hash fields. A hash left with only `__meta` is deleted and
removed from its index set. It returns the number of members removed. A row from
`replace()` with no member in `series:{name}` is never pruned. A row with an old
member from an earlier write is pruned by that member's score.

**`forget()`** deletes the three hashes of a name, their index set entries and
`series:{name}`.

**`wipe()`** deletes every hash in the index sets, their `series:` sets, the
index sets, `{p}otlp_start` and `{p}layout`.

## Read fixture

[`fixtures/layout/store.jsonl`](fixtures/layout/store.jsonl) is one store, one
Redis command per line as a JSON array, written by php-metrics and
django-metrics with prefix `metrics:`. It has no layout key. Run the commands on
an empty database without a client prefix.
[`fixtures/layout/expected.txt`](fixtures/layout/expected.txt) is the scrape of
that store by php-metrics v1.0.0-rc.2, before the layout key existed.

## Write cases

[`fixtures/layout/writes.json`](fixtures/layout/writes.json) is a list of
cases. Each case says which calls to make and what the store then holds. Gauges
have no cases. Use a real Redis on a platform whose `long double` is wider than a
`double`, such as the official Linux images on x86-64 or arm64. Redis adds with
that type, so elsewhere a total like `4.9` can have other digits.

To run a case, start with an empty database and no client prefix. Send the Redis
commands in `before`. Then make the calls in `steps`, in order.

- `settings` configures the library. `now` is the Unix time of every write.
- Each `writer` number is its own registry with those settings.
- `op` is `counter` or `histogram`, which define a metric, or `inc` or
  `observe`, which record. `histogram` has `buckets`.
- A step with `refused` must leave the store unchanged. How the library reports
  it is up to the library. Every other step must succeed without an error.

Then compare the whole database with `store`.

- The database holds exactly the keys in `store`.
- The JSON type gives the Redis type. A string is a string key. An array is a
  set, compared without order. An object with number values is a sorted set, with
  scores compared as numbers. An object with string values and a `__meta` object
  is a hash.
- Fields and values are compared byte for byte, except `__meta`. It is compared
  as parsed JSON, with numbers by value.

## Keys and fields only django-metrics writes

What php-metrics does with them, checked by running it on a store seeded by
django-metrics at commit f64210a. "Kept" means unchanged.

| Key or field | Read | Write | `replace()` | `prune()` | `forget()` | `wipe()` |
| --- | --- | --- | --- | --- | --- | --- |
| `{p}owners:{name}`, hash: label values to host name | Ignored | Kept, none added | Kept, also for removed rows | Kept, also for removed series | Kept | Kept |
| `{p}:exemplars:{name}`, hash: bucket field to exemplar | Ignored, not rendered | Kept | Kept | Kept | Kept | Kept |
| `{p}collection_minutes`, hash: gauge key to minute | Ignored | Kept | Kept | Kept | Kept | Kept |
| `{p}lock:collect:{minute}`, string with a TTL | Ignored | Kept | Kept | Kept | Kept | Kept |
| `expires` in `__meta`, seconds | Ignored, old samples are shown | Kept | Dropped with the old `__meta` | Ignored, its own window applies | Deleted with the hash | Deleted with the hash |
| `compat` in `__meta`, `true` | Ignored | Kept | Dropped with the old `__meta` | Ignored | Deleted with the hash | Deleted with the hash |
| `{"b":"created","labelValues":[...]}` field in a counter | Not understood, see below | Kept, none added | Counters have no `replace()` | Removed with its series | Deleted with the hash | Deleted with the hash |
| The same field in a histogram | Ignored | Kept, none added | Histograms have no `replace()` | Removed with its series | Deleted with the hash | Deleted with the hash |

php-metrics reads a `created` field in a counter as one more series, with the
field name as its label values. So the scrape of such a counter is wrong:

- With no labels, it has a second sample without labels, holding the creation
  time.
- With two labels, default labels included, it has samples like
  `{queue="created",environment="Array"}`.
- With any other number of labels, it has `# Error:` comment lines.

PHP also raises "Array to string conversion" warnings. An application that turns
warnings into exceptions cannot render the store. Do not render a store that
holds django-metrics `compat` counters with php-metrics.

django-metrics also writes `series:` scores with a fraction for metrics that have
`expires`.
