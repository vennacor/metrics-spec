# Rust

How [the common interface](../interface.md) is written in
[rust-metrics](https://github.com/vennacor/rust-metrics), a public repository. It
has no release yet, so add it from git:

```toml
vennacor-metrics = { git = "https://github.com/vennacor/rust-metrics", features = ["redis"] }
```

Only shared metrics need the `redis` feature.

## Spelling

| Operation | Rust |
| --- | --- |
| `counter` | `metrics.counter(name, help, labels)`, shared: `metrics.shared_counter(name, help, labels)` |
| `gauge` | `metrics.gauge(name, help, labels)` |
| `histogram` | `metrics.histogram(name, help, labels, buckets)`, shared: `metrics.shared_histogram(name, help, labels, buckets)` |
| `inc`, `dec` | `handle.inc(values)`, `handle.inc_by(values, by)`, `gauge.dec(values)`, `gauge.dec_by(values, by)` |
| `set` | `gauge.set(values, value)` |
| `observe` | `histogram.observe(values, value)` |
| `time` | `histogram.time(values, \|\| ...)`, or `let _timer = histogram.start(values);`, which observes when dropped |
| `render` | `metrics.render()`, for a route of the app with `CONTENT_TYPE` as its content type |
| `flush` | `metrics.flush()` |
| `prune`, `forget`, `wipe` | Not supported |
| `fake` | `let fake = Metrics::fake();`, then pass `fake.metrics()` to the code under test |
| assertions | `fake.assert_incremented(name, labels)`, `assert_incremented_by(name, labels, by)`, `assert_set(name, labels, value)`, `assert_observed(name, labels)`, `assert_observed_times(name, labels, times)`, `assert_nothing_recorded()` |

Defining a metric returns a handle, and recording works only through handles.
Label names and values are arrays, `["status"]` and `["paid"]`, with the values in
the order of the names. Values are `&str`. A call with the wrong number of values
does not compile. Empty `buckets`, `&[]`, means the default list.

In the assertions, labels are name and value pairs, `&[("status", "paid")]`, and
`&[]` matches every series.

## Example

```rust
use vennacor_metrics::{Metrics, Shared};

fn main() {
    let metrics = Metrics::builder("shop")
        .default_label("environment", "production")
        .shared(
            Shared::new("redis://127.0.0.1:6379/0")
                .prefix("shop_metrics_")
                .namespace("shop")
                .default_label("environment", "production"),
        )
        .build()
        .expect("valid metrics settings");

    let checkout = metrics.histogram("checkout_seconds", "Checkout duration", ["method"], &[0.1, 0.5, 1.0]);
    let total = checkout.time(["card"], || 42);

    let orders = metrics.shared_counter("orders_total", "Orders placed", ["channel"]);
    orders.inc(["web"]);
    orders.inc_by(["api"], 5.0);

    println!("{total}\n{}", metrics.render().expect("metrics render"));
    metrics.flush();
}
```

In a test:

```rust
use vennacor_metrics::Metrics;

fn place_order(metrics: &Metrics) {
    metrics
        .shared_counter("orders_total", "Orders placed", ["channel"])
        .inc(["web"]);
}

#[test]
fn an_order_is_counted() {
    let fake = Metrics::fake();

    place_order(fake.metrics());

    fake.assert_incremented_by("orders_total", &[("channel", "web")], 1.0);
}
```

## Behavior

- In strict mode a mistake panics. Otherwise it is reported and the call does
  nothing. If the mistake is in the definition, or a shared metric is defined
  without `.shared(...)`, the handle also drops every later value. Strict mode is
  on when the app is built with debug assertions, as `cargo run` and `cargo test`
  do by default. `strict(true)` or `strict(false)` on the builder overrides this. A
  fake is always strict.
- Reports are `tracing` errors with the target `vennacor_metrics`. The app must
  install a `tracing` subscriber to see them.
- `build()` returns an error when the settings are invalid.
- Shared metrics use the prefix, namespace and default labels of `Shared`, not
  those of the builder. The namespace must be set, and may be empty. The default
  buckets are the builder's.
- `prefix` on `Shared` must be the same as in the other apps. The default is
  `metrics:`, but `<namespace>_metrics_` in django-metrics and `<app>_metrics_` in
  laravel-metrics. If the [prefix in the
  keys](../redis-layout.md#prefix) differs, the values go to a separate store and
  nothing is reported.
- `max_series` on `Shared` sets the series limit, and `max_series_for` sets it for
  one metric, by its name without the namespace. 0 means no limit.
- Recording a shared metric does not wait for Redis. A background thread sends the
  values, and reports Redis failures and a stored definition that differs. A
  reached series limit is reported from there or by the call that records.
- While Redis is down, values stay in memory and are sent when it answers again,
  as in [Sending in the background](../interface.md#sending-in-the-background).
  Values are sent in groups of 200 series. If sending a group fails, that group is
  dropped, because Redis may have counted it, and the other groups are kept.
- `flush()` blocks its thread for at most about one second. Dropping the last
  `Metrics` and shared handle sends the rest in the same way. Handles kept in a
  `static` are never dropped, so call `flush()` at the end of `main`.
- `render()` returns local metrics only. Another app serves the shared totals.
- `registry(registry)` on the builder adds the metrics to the app's own
  `prometheus` registry, and `render()` then returns both. A collector in that
  registry must not define a metric while it collects, or the scrape hangs.
- `process_metrics()` on the builder adds the process metrics on Linux.
- A fake has no namespace and no default labels. Shared metrics work on it without
  settings and without Redis. An assertion about a metric or label that does not
  exist fails.

## Not supported

- `prune`, `forget`, `wipe` and reading the shared totals. Use another library on
  the same store.
- Shared gauges.
- Changing the buckets of a single metric in the settings. `default_buckets` on the
  builder changes the default list.
- A series limit for local metrics.
- Redis Cluster, Redis Sentinel, encrypted connections (`rediss://`) and a Redis
  client made by the app.
- Sending the last values when a signal or `std::process::exit` ends the process.
  Call `flush()` first.
- The [built-in metrics](../built-in-metrics.md).
