# The common interface

The operations every metrics library offers and how they behave. Names below are
the common ones. Each library spells them in its language's own style:

- [PHP and Laravel](languages/php.md)
- [Python and Django](languages/python.md)

A library may offer more than this. It must not give one of these operations a
different meaning.

## Defining a metric

| Operation | Takes |
| --- | --- |
| `counter` | name, help text, label names |
| `gauge` | name, help text, label names |
| `histogram` | name, help text, label names, buckets |

- Label names and buckets are optional. Without buckets, a histogram uses the
  library's default list: 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75,
  1, 2.5, 5, 7.5, 10. An app can change the default list and the buckets of a
  single metric in its settings.
- The exported name is `<namespace>_<name>`. The app sets the namespace. With an
  empty namespace the exported name is the name alone. PHP does not support this
  yet.
- Metric names match `[a-zA-Z_:][a-zA-Z0-9_:]*` and label names
  `[a-zA-Z_][a-zA-Z0-9_]*`. Label names starting with `__` are refused, and so
  is `le` on a histogram. A metric lists each label name once. PHP does not check
  this yet.
- Default labels come from the settings and are added to every metric, after the
  metric's own labels. A metric's own label cannot repeat a default label.
- Label order is part of the definition. Two libraries sharing a metric must
  define the same type, labels in the same order, default labels included, and
  the same buckets. Help text may differ.
- Defining a metric again with the same definition is allowed. A definition that
  differs is a mistake, and the first one keeps working.

There is no summary type: quantiles from several processes cannot be combined.
Use a histogram.

## Recording

| Operation | Works on | Effect |
| --- | --- | --- |
| `inc` | counter, gauge | Adds 1, or the given amount |
| `dec` | gauge | Subtracts 1, or the given amount |
| `set` | gauge | Replaces the value |
| `observe` | histogram | Records one value |
| `time` | histogram | Runs code and observes how many seconds it took |

- A counter never goes down. A negative amount is a mistake.
- Values are finite numbers. NaN and the infinities are a mistake.
- Every label of the metric must be given, and no other.
- `time` observes the duration when the code fails too, and passes the failure on
  unchanged.

Label values become text: true and false are `true` and `false`, a missing value
(`null`, `None`) is an empty string, and an enum is its value. Long and
invalid text is handled as in
[Text of fields and members](redis-layout.md#text-of-fields-and-members).

Keep label values few. A user id, an email address or a full URL as a label
value makes a new series each time. Every library that stores series in Redis
limits the number of series per metric and drops new series beyond it. The limit
is 1000 unless the app sets another. Laravel and Django allow
`http_request_duration_seconds` 10000.

## Mistakes and failures

Recording a metric must never break the app.

| What went wrong | While developing and in tests | In production |
| --- | --- | --- |
| A mistake: unknown metric, wrong labels, wrong operation, bad value, a conflicting definition | Raises an error | Reported, at most once an hour for each message, and that call is dropped |
| Redis is down or slow | Reported, and recording to Redis pauses for 30 seconds | The same |

- Values recorded during a pause are lost. They are not sent later.
- Each process pauses on its own.
- Connection and read timeouts are short, because recording happens while a
  request is being served. The library sets them when it makes the client.
  When the app passes its own client, the app sets them.
- Reading and maintenance do report failure to the caller: `render`, `prune`,
  `forget` and `wipe` raise.

How a library knows that it is in development is in its language page.

## Reading and maintenance

| Operation | Effect |
| --- | --- |
| `render` | Returns every metric in the Prometheus text format |
| `flush` | Sends buffered values now |
| `prune` | Deletes series not written for the given time |
| `forget` | Deletes one metric's stored data |
| `wipe` | Deletes the stored data of every metric under the prefix |

`prune`, `forget` and `wipe` exist only in libraries that store series in Redis.

## Buffering

With buffering on, values are kept in memory and sent together. A web request or
a job sends them when it ends. A process that keeps running must send them
itself, with `flush` or through its framework's integration. Values still in the
buffer when a process is killed are lost.

Buffering changes when a value is written, never what is written.

## Testing

`fake` replaces the store with a record of calls in memory, so a test needs no
Redis. While it is on, mistakes raise.

| Assertion | Passes when |
| --- | --- |
| incremented | The metric was increased. Optionally: with these labels, by this amount |
| set | The metric was set to this value. Optionally: with these labels |
| observed | The histogram recorded a value. Optionally: with these labels, this many times |
| nothing recorded | No metric was recorded |

Labels given to an assertion may be some of the metric's labels. The others are
not compared.

## Built-in metrics

Built-in metrics are off until the app turns them on, group by group. Their
names, labels and buckets are in [built-in-metrics.md](built-in-metrics.md).

## Metrics shared between languages

Apps in several languages can write to the same counter or histogram in one
Redis store. They need:

- the same Redis database, prefix, namespace and default label names. Two apps
  with different default label values write separate series of one metric,
- the same definition of the metric, as described above,
- library versions that follow the [Redis layout](redis-layout.md).

Share counters and histograms only. Two apps setting one gauge overwrite each
other.

Scrape the store through one app. Every app that serves it returns the same
totals, so scraping two of them counts everything twice.

### Languages with a native Prometheus client

PHP and Python web processes cannot keep totals in memory, so their libraries
store every metric in Redis. In a language where one process serves all requests,
the library builds on the usual Prometheus client instead. No such library exists
yet. These rules are for the first one:

- A metric is local unless it is marked as shared. Local metrics live in the
  process and are scraped from it. No Redis is needed until a metric is shared.
- Only counters and histograms can be shared.
- Shared metrics have their own settings: Redis address, prefix, namespace and
  default labels.
- Shared values are buffered and sent every second and when the process stops. A
  batch whose result is unknown, such as after a timeout, is not sent again,
  because it could count twice.
- The process does not serve shared totals. The app that owns the store does.
- One name used for both a local and a shared metric is a mistake.
- Process metrics keep the names Prometheus clients normally give them, without
  the namespace.
