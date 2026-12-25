# The common interface

The operations every metrics library offers and how they behave. Names below are
the common ones. Each library spells them in its language's own style:

- [PHP and Laravel](languages/php.md)
- [Python and Django](languages/python.md)
- [Rust](languages/rust.md)
- [Go](languages/go.md)
- [Elixir](languages/elixir.md)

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
  is `le` on a histogram, default labels included. A metric lists each label name
  once. PHP does not yet refuse a repeated name, or `le` as a default label.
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
(`null`, `None`) is an empty string, and an enum is its value. PHP refuses enums
that have no backing value. Long and invalid text is handled as in
[Text of fields and members](redis-layout.md#text-of-fields-and-members).

Keep label values few. A user id, an email address or a full URL as a label
value makes a new series each time. Every library that stores series in Redis
limits the number of series per metric and drops new series beyond it. The limit
is 1000 unless the app sets another. Laravel and Django allow
`http_request_duration_seconds` 10000.

A gauge collected on a schedule is different, because each run replaces all of its
series. PHP applies no limit to it. Django refuses a run that has more series than
the limit: it stores none of them and keeps the earlier ones.

## Mistakes and failures

Recording a metric must never break the app.

| What went wrong | While developing and in tests | In production |
| --- | --- | --- |
| A mistake in a call: unknown metric, wrong labels, wrong operation, bad value, a definition that differs from the first one | Raises an error | Reported, at most once an hour for each message, and that call is dropped |
| A write the store refuses: the stored labels or buckets differ, or the series limit is reached | Raises an error. For values sent by `flush` or at the end of a request, reported | Reported, at most once an hour for each message, and that value is dropped |
| Redis is down or slow, or the store has a layout version the library does not support | Reported, and writing to Redis pauses for 30 seconds | The same |

- The last row, the pause and the short timeouts are for libraries that write to
  Redis while a request is being served. A library that sends from a background
  thread follows [Sending in the background](#sending-in-the-background) instead.
- What is due to be written during a pause is dropped. Values still in a buffer
  when the pause ends are written as usual.
- Processes need not share a pause. PHP keeps it between requests only with APCu,
  see [PHP and Laravel](languages/php.md#behavior).
- Connection and read timeouts are short, about 0.1 seconds, because recording
  happens while a request is being served. The library sets them when it makes the
  client. When the app passes its own client, the app sets them. Laravel does not
  set them yet, so a slow Redis can hold up its requests.
- Reading and maintenance do report failure to the caller: `render`, `prune`,
  `forget` and `wipe` raise.

How a library knows that it is in development is in its language page.

## Reading and maintenance

| Operation | Effect |
| --- | --- |
| `render` | Returns every metric in the Prometheus text format |
| `flush` | Sends buffered values without waiting for the end of the request or job |
| `prune` | Deletes series not written for the given time |
| `forget` | Deletes one metric's stored data |
| `wipe` | Deletes the stored data of every metric under the prefix |

`prune`, `forget` and `wipe` exist only in libraries that store series in Redis.
They act on the whole store, including what other apps wrote to it.

## Buffering

With buffering on, values are kept in memory and sent together. A web request or
a job sends them when it ends. A process that keeps running must send them
itself, with `flush` or through its framework's integration. Values still in the
buffer when a process is killed are lost.

Buffering changes when a value is written, never what is written.

A batch is sent once. If sending fails, for any reason, it is dropped and
reported. After a timeout nobody knows whether Redis applied it, so sending it
again could count it twice. A library that sends from a background thread keeps
the values it had not sent yet, see
[Sending in the background](#sending-in-the-background).

Some Redis clients send a write again on their own, and do so by default. The
library turns this off when it makes the client. When the app passes its own
client, the app turns it off, and the library does not check that. Which clients do
this is in the language pages. For Redis Cluster in Python it cannot be turned off
yet.

## Testing

`fake` keeps recorded values in memory instead of writing them, so a test needs
no Redis. While it is on, mistakes raise. It replaces recording only: `render`,
`prune`, `forget` and `wipe` still use the real store.

| Assertion | Passes when |
| --- | --- |
| incremented | The metric was increased. Optionally: with these labels, by this amount in total |
| set | The last value the metric was set to is this one. Optionally: with these labels |
| observed | The histogram recorded a value. Optionally: with these labels, this many times |
| nothing recorded | No metric was recorded |

Labels given to an assertion may be some of the metric's labels. The others are
not compared. Without an amount or a number of times, any will do. Decreases and
increases by zero do not count as increases.

Python differs today: its set assertion passes if any of the values matches, and
its incremented assertion adds decreases and zeros too.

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

Apps with the same prefix and namespace share every metric that has the same
name, not only the ones meant to be shared. Before pointing two apps at one
prefix:

- Turn on each group of built-in metrics that has gauges in one app only. The same
  goes for the app's own gauges. A gauge collected on a schedule replaces all of
  its stored series, so each app's run deletes what the other one stored. Default
  labels with different values do not prevent that.
- Turn on a group listed under
  [Not done yet](built-in-metrics.md#not-done-yet) in one app only. If the
  definitions differ, the app that writes first decides, and the other app's
  values are dropped.
- Let only one Django app on a prefix collect gauges on a schedule. Django apps
  with the same prefix share one lock for each minute, so the others skip that run
  even if their gauges or namespace differ.
- `prune` deletes the old series of every app on the prefix, so the app with the
  shortest time decides for all of them. Laravel runs it every day, for series not
  written for 90 days unless the app sets another time. The series limit counts
  the series of all apps together.
- If two apps cannot follow these rules, give them separate prefixes.

Scrape the store through one app. Every app that serves it returns the same
counters and histograms, so scraping two of them counts everything twice. If
Django writes gauges that expire, or metrics in its compatibility mode, scrape
through Django: PHP shows expired gauges, and wrong samples for such counters, see
[Keys and fields only django-metrics writes](redis-layout.md#keys-and-fields-only-django-metrics-writes).

### Languages with a native Prometheus client

PHP and Python web processes cannot keep totals in memory, so their libraries
store every metric in Redis. In a language where one process serves all requests,
the library builds on the usual Prometheus client instead, as those for
[Rust](languages/rust.md), [Go](languages/go.md) and
[Elixir](languages/elixir.md) do. These rules are for all of them:

- A metric is local unless it is marked as shared. Local metrics live in the
  process and are scraped from it. No Redis is needed until a metric is shared.
- Only counters and histograms can be shared.
- Shared metrics have their own settings: Redis address, prefix, namespace and
  default labels.
- Shared values are buffered and sent from a background thread, every second and
  when the process stops, by the rules in
  [Sending in the background](#sending-in-the-background).
- The process does not serve shared totals. The app that owns the store does.
- One name used for both a local and a shared metric is a mistake.
- Process metrics keep the names Prometheus clients normally give them, without
  the namespace.

#### Sending in the background

A background thread holds up no request, so it can wait longer for Redis and keep
what it could not send. Recording itself never waits for Redis. The library sends
on its own schedule, so a request or job does not send at its end and does not
need `flush`. As in [Buffering](#buffering), the Redis client must not repeat a
write by itself.

- Before it sends values, the library checks that the connection works, and
  connects again if it does not. If that fails for any reason, including a refused
  login or a server that is still loading, nothing was sent. All values stay in
  memory, new ones are added to them, and the library tries again about a second
  later. There is no 30-second pause.
- If sending fails after values went out, the values that may have reached Redis
  are dropped and never sent again. Values not sent yet stay in memory.
- Values Redis refuses are dropped. If the store has a layout version that the
  library does not support or cannot read, that is all of them.
- Connection and read timeouts are about 1 second each.
- A failure is reported at most once an hour for each message, also while
  developing. The report says whether values were kept or dropped.
- The series limit also bounds what is kept in memory. New series over it are
  dropped and reported, also during an outage. With a limit of 0 nothing bounds it.
- `flush` and the end of the process make one try and wait at most about 1 second.
  What is still in memory when the process ends is lost.
