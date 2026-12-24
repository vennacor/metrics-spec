# Go

How [the common interface](../interface.md) is written in
[go-metrics](https://github.com/vennacor/go-metrics), a public repository. It has
no release yet, so add it from its main branch:

```sh
go get github.com/vennacor/go-metrics@main
```

The package is called `metrics`. It needs Go 1.26 or newer.

## Spelling

| Operation | Go |
| --- | --- |
| `counter` | `m.Counter(name, help, labels...)`, shared: `m.SharedCounter(name, help, labels...)` |
| `gauge` | `m.Gauge(name, help, labels...)` |
| `histogram` | `m.Histogram(name, help, buckets, labels...)`, shared: `m.SharedHistogram(name, help, buckets, labels...)` |
| `inc`, `dec` | `handle.Inc(values...)`, `handle.Add(by, values...)`, `gauge.Dec(values...)`, `gauge.Sub(by, values...)` |
| `set` | `gauge.Set(value, values...)` |
| `observe` | `histogram.Observe(value, values...)` |
| `time` | `defer histogram.ObserveSince(time.Now(), values...)` in the function to time |
| `render` | `m.Handler()`, an `http.Handler` for a route of the app, or `m.Render()` for the text |
| `flush` | `m.Flush()`, and `m.Close()` before the process exits |
| `prune`, `forget`, `wipe` | Not supported |
| `fake` | `fake := metrics.NewFake(t)`, then pass `fake.Metrics()` to the code under test |
| assertions | `fake.AssertIncremented(name, labels)`, `AssertIncrementedBy(name, labels, by)`, `AssertSet(name, labels, value)`, `AssertObserved(name, labels)`, `AssertObservedTimes(name, labels, times)`, `AssertNothingRecorded()` |

Defining a metric returns a handle, and recording works only through handles.
Label names and values are plain arguments, `"status"` and `"paid"`, with the
values in the order of the names. Values are strings. A call with the wrong number
of values compiles and is a mistake when it runs. `nil` buckets mean the default
list.

In the assertions, labels are a map, `map[string]string{"status": "paid"}`, and
`nil` matches every series.

## Example

```go
package main

import (
	"fmt"
	"log"
	"time"

	metrics "github.com/vennacor/go-metrics"
)

func main() {
	m, err := metrics.New(metrics.Config{
		Namespace:     "shop",
		DefaultLabels: [][2]string{{"environment", "production"}},
		Shared: &metrics.Shared{
			URL:           "redis://127.0.0.1:6379/0",
			Prefix:        "shop_metrics_",
			Namespace:     "shop",
			DefaultLabels: [][2]string{{"environment", "production"}},
		},
	})
	if err != nil {
		log.Fatal(err)
	}
	defer m.Close()

	seconds := m.Histogram("checkout_seconds", "Checkout duration", []float64{0.1, 0.5, 1}, "method")
	checkout := func() {
		defer seconds.ObserveSince(time.Now(), "card")
	}
	checkout()

	orders := m.SharedCounter("orders_total", "Orders placed", "channel")
	orders.Inc("web")
	orders.Add(5, "api")

	text, err := m.Render()
	fmt.Println(text, err)
}
```

In a test:

```go
package shop

import (
	"testing"

	metrics "github.com/vennacor/go-metrics"
)

func placeOrder(m *metrics.Metrics) {
	m.SharedCounter("orders_total", "Orders placed", "channel").Inc("web")
}

func TestAnOrderIsCounted(t *testing.T) {
	fake := metrics.NewFake(t)

	placeOrder(fake.Metrics())

	fake.AssertIncrementedBy("orders_total", map[string]string{"channel": "web"}, 1)
}
```

## Settings left out

Go cannot tell a setting that is left out from an empty one. Three settings of
`Shared` therefore differ from the other libraries:

- `MaxSeries: 0` means the default of 1000. In the other libraries 0 means no
  limit. Here a negative number does. In `MaxSeriesFor`, which sets the limit for
  one metric by its name without the namespace, 0 means no limit too.
- An empty `Prefix` means `metrics:`. In the other libraries an empty prefix gives
  the same keys as `metrics`, so set `Prefix: "metrics"` to share with such an app.
- A `Namespace` that is left out is no error. The names then have no namespace.
  PHP and Rust refuse a namespace that is left out. Django and Laravel have a
  default for it.

## Behavior

- Under `go test` a mistake panics. Otherwise it is reported and the call does
  nothing. If the mistake is in the definition, or a shared metric is defined
  without `Shared`, the handle also drops every later value.
  `Mistakes: metrics.Panic` or `Mistakes: metrics.Report` in `Config` overrides
  this. On a fake, a mistake marks the test as failed and the test goes on.
- Reports are `slog` errors. They go to `Logger` in `Config`, or to
  `slog.Default()`.
- `New` returns an error when the settings are invalid.
- Shared metrics use the prefix, namespace and default labels of `Shared`, not
  those of `Config`. The default buckets are those of `Config`.
- `Prefix` must be the same as in the other apps. The default is `metrics:`, but
  `<namespace>_metrics_` in django-metrics and `<app>_metrics_` in laravel-metrics.
  If the [prefix in the keys](../redis-layout.md#prefix) differs, the values go to a
  separate store and nothing is reported.
- Recording a shared metric does not wait for Redis. A goroutine sends the values,
  and reports Redis failures and a stored definition that differs. A reached series
  limit is reported from there or by the call that records.
- While Redis is down, values stay in memory and are sent when it answers again,
  as in [Sending in the background](../interface.md#sending-in-the-background).
  Values are sent in groups of up to 200 series. If sending a group fails, that
  group is dropped, because Redis may have counted it, and the other groups are
  kept.
- `Flush()` waits at most one second. `Close()` waits at most about one second,
  then drops what is left. Shared values recorded after `Close()` are dropped, and
  local metrics keep working. A process that ends without `Close()` loses what was
  not sent yet. `os.Exit` and `log.Fatal` skip a deferred `Close()`.
- `Handler()` and `Render()` return local metrics only. Another app serves the
  shared totals.
- `Registry` in `Config` adds the metrics to the app's own `prometheus` registry,
  and `Handler()` and `Render()` then return both.
- `ProcessMetrics` in `Config` adds the process and Go runtime metrics.
- A fake has no namespace and no default labels. Shared metrics work on it without
  settings and without Redis. An assertion about a metric or label that does not
  exist fails.

## Not supported

- `prune`, `forget`, `wipe` and reading the shared totals. Use another library on
  the same store.
- Shared gauges.
- Changing the buckets of a single metric in the settings. `DefaultBuckets` in
  `Config` changes the default list.
- A series limit for local metrics.
- Redis Cluster, Redis Sentinel, encrypted connections (`rediss://`) and a Redis
  client made by the app.
- The [built-in metrics](../built-in-metrics.md).
