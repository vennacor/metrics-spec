# Elixir

How [the common interface](../interface.md) is written in
[elixir-metrics](https://github.com/vennacor/elixir-metrics), a public repository.
It is not on Hex and has no release yet, so add it from its main branch:

```elixir
{:vennacor_metrics, github: "vennacor/elixir-metrics"}
```

The module is called `VennacorMetrics`. It needs Elixir 1.17 and OTP 26, or newer,
and builds on the `prometheus` package.

## Spelling

| Operation | Elixir |
| --- | --- |
| `counter` | `counter(name, help, labels: [...])`, shared: add `shared: true` |
| `gauge` | `gauge(name, help, labels: [...])` |
| `histogram` | `histogram(name, help, labels: [...], buckets: [...])`, shared: add `shared: true` |
| `inc`, `dec` | `VennacorMetrics.inc(name, labels)`, `inc(name, amount, labels)`, `dec(name, labels)`, `dec(name, amount, labels)` |
| `set` | `VennacorMetrics.set(name, value, labels)` |
| `observe` | `VennacorMetrics.observe(name, value, labels)` |
| `time` | `VennacorMetrics.time(name, labels, fn -> ... end)`, which returns what the function returned |
| `render` | `plug VennacorMetrics.Plug, path: "/metrics"` in the endpoint, or `VennacorMetrics.render()` for the text |
| `flush` | `VennacorMetrics.flush()`. A normal stop of the app sends by itself, but the end of a script does not |
| `prune`, `forget`, `wipe` | Not supported |
| `fake` | `fake()` from `VennacorMetrics.Testing`, in `setup` or in the test |
| assertions | `assert_incremented(name, by: amount, labels: [...])`, `assert_set(name, value, labels: [...])`, `assert_observed(name, times: count, labels: [...])`, `assert_nothing_recorded()` |

The defining functions are in `VennacorMetrics.Definition`. They make a list that the
app gives to the library as `metrics` when it starts. Metrics cannot be added later.

Names are atoms or strings. Labels are a keyword list or a map, in any order, and
can be left out for a metric without labels. A label value is anything that
`to_string/1` accepts, and `nil` is an empty string.

## Example

```elixir
defmodule Shop.Metrics do
  import VennacorMetrics.Definition

  def all do
    [
      histogram(:checkout_seconds, "Checkout duration",
        labels: [:method],
        buckets: [0.1, 0.5, 1]
      ),
      counter(:orders_total, "Orders placed", labels: [:channel], shared: true)
    ]
  end
end
```

Start the library first in the supervision tree. It then stops last, and also sends
what the others record while they stop:

```elixir
children = [
  {VennacorMetrics,
   namespace: "shop",
   default_labels: [environment: "production"],
   shared: [
     url: "redis://127.0.0.1:6379/0",
     prefix: "shop_metrics_",
     namespace: "shop",
     default_labels: [environment: "production"]
   ],
   metrics: Shop.Metrics.all()},
  ShopWeb.Endpoint
]
```

Then record from any process:

```elixir
VennacorMetrics.time(:checkout_seconds, [method: "card"], fn -> Shop.checkout() end)

VennacorMetrics.inc(:orders_total, channel: "web")
VennacorMetrics.inc(:orders_total, 5, channel: "api")
```

In a test, with the library running as in the app:

```elixir
defmodule Shop.OrdersTest do
  use ExUnit.Case, async: true

  import VennacorMetrics.Testing

  setup do: fake()

  test "an order is counted" do
    Shop.place_order()

    assert_incremented(:orders_total, by: 1, labels: [channel: "web"])
  end
end
```

## Behavior

- Under Mix in the `dev` and `test` environments a mistake raises `ArgumentError`.
  Everywhere else, also in a release, it is reported and the call does nothing.
  `mistakes: :raise` or `mistakes: :report` overrides this. On a fake, a mistake
  always raises.
- A mistake in `time` never hides a failure of the function. If the function itself
  fails, the mistake is reported. On a fake, it then fails the test at its end.
- A mistake in a definition or in the settings stops the start, in every
  environment. That includes two definitions of one name that differ, a shared gauge,
  and a shared metric without the `shared` settings.
- Reports are `Logger` errors.
- Recording while the library is not running does nothing. It is reported and never
  raises.
- Shared metrics use the prefix, namespace and default labels of `shared`, not those
  outside it. `namespace` is required there and may be empty. The default buckets are
  those of `default_buckets` for both.
- `prefix` must be the same as in the other apps. The default is `metrics:`, but
  `<namespace>_metrics_` in django-metrics and `<app>_metrics_` in laravel-metrics.
  If the [prefix in the keys](../redis-layout.md#prefix) differs, the values go to a
  separate store and nothing is reported.
- An empty `prefix` means `metrics:`. In the other libraries an empty prefix can give
  the same keys as `metrics`, so set `prefix: "metrics"` to share with such an app.
- `max_series` in `shared` sets the series limit, and `max_series_for` the limit of
  one metric by its name without the namespace. 0 means no limit.
- Recording a shared metric does not wait for Redis. A process of the library sends
  the values and reports Redis failures, a reached series limit and a stored
  definition that differs. These never raise.
- While Redis is down, values stay in memory and are sent when it answers again, as
  in [Sending in the background](../interface.md#sending-in-the-background). Values
  are sent in groups of up to 200 series. If sending a group fails, that group is
  dropped, because Redis may have counted it, and the other groups are kept.
- `flush()` and a normal stop of the app each wait at most about one second.
  `System.halt/1` and a killed VM lose what was not sent yet.
- A script, a Mix task and a release's `eval` do not stop the app when they end. Call
  `flush()` as their last step, or what was not sent yet is lost without a report.
- Under Mix in the `test` environment shared metrics are checked but not sent.
  `send: true` in `shared` sends them there too, and `send: false` turns sending off
  anywhere.
- `VennacorMetrics.Plug` and `render()` return local metrics only. Another app serves
  the shared totals. While the library is not running, the plug answers with status
  503.
- `registry: :default` puts the metrics in the default registry of `prometheus`, or
  in another one by its name, and the plug and `render()` then return that registry's
  other metrics too.
- `vm_metrics: true` adds the metrics of the Erlang VM, without the namespace and the
  default labels.
- `telemetry` takes the app's `Telemetry.Metrics` definitions and records their
  events. Their names get no namespace. `tags` must be a list. Summaries are skipped
  and reported once. A mistake in an event is reported and never raises. On a fake it
  fails the test at its end. An event without the measurement is skipped without a
  report, except by a counter.
- A fake catches the test process, its tasks, and the processes it starts, so tests
  can run at the same time. It does not catch a process made with a bare `spawn`, or
  a process such as a GenServer that a task of the app's own `Task.Supervisor` starts.
  `fake(global: true)` catches every process without a fake of its own, for a test
  that is not `async`. Assertions take names without the namespace. One about a
  metric or label that does not exist fails.

## Built-in metrics

Three groups of the [built-in metrics](../built-in-metrics.md) are supported. They
are local metrics, so they are never added to those of another app in Redis.

| Setting | Metrics | Needs |
| --- | --- | --- |
| `http_requests: true` | `http_request_duration_seconds` | Phoenix, with the `Plug.Telemetry` line that it generates in the endpoint |
| `jobs: true` | `queue_job_duration_seconds`, `queue_job_wait_seconds` | Oban |
| `queue_sizes: [queues: [:mail]]` | `queue_size`, `queue_oldest_pending_job_age_seconds` | Oban on PostgreSQL |

- `http_requests: [except: ["/health"]]` leaves out exactly these paths, so not
  `/health/live`. Requests that a plug above the `Plug.Telemetry` line answers are not
  recorded. With `debug_errors: true`, which Phoenix sets in `dev`, some failed
  requests are not recorded either. The time runs until the answer starts, so the
  sending of a long answer is not in it.
- If `send_file` cannot read its file, `status` is the one that the answer was meant to
  have, even if the client gets 500.
- A request that passes the `Plug.Telemetry` line twice, as with a second endpoint, is
  recorded once. Its time and `route` then start at the second line.
- What happens over a websocket, in LiveView or in channels, is not recorded.
- A job attempt whose node crashed, or stopped before the job ended, is not recorded,
  because Oban reports nothing for it. One whose process is killed in the moment
  after the job ended is recorded twice, because Oban reports it twice.
- `queue_sizes` also takes `oban: MyApp.Oban` for another instance of Oban, and a
  list of such settings for several. The sizes are measured every 15 seconds, but
  not under Mix in the `test` environment.
- If a measurement fails, or Oban stops on the node, the gauges keep their last
  values. A failed query is reported. An Oban that does not run is not, and neither is
  a wrong `oban` name, which gives no gauges.
- Every node with `queue_sizes` measures the same queues. Summing duplicates
  jobs. A maximum can keep an older, higher value after another node sees
  an empty queue. Current gauges alone cannot identify the freshest sample.

## Not supported

- `prune`, `forget`, `wipe` and reading the shared totals. Use another library on
  the same store.
- Shared gauges.
- Changing the buckets of a single metric in the settings. `default_buckets` changes
  the default list.
- A series limit for local metrics.
- Local values beyond 1e290 in either direction, and characters in the help text of a
  local metric that `prometheus` refuses, such as a euro sign. Such a help text stops
  the start.
- Redis Cluster, Redis Sentinel, encrypted connections (`rediss://`), a host name that
  has only an IPv6 address, and a Redis client made by the app.
- The other groups of built-in metrics.

## Targets for future releases

These options are planned and off by default. The [built-in tables](../built-in-metrics.md)
define the local measurements for Phoenix, LiveView, Oban, Ecto, Req and
the browser. They leave shared metrics and Redis layout v1 unchanged.

### Phoenix Ecto request accounting

Start the request scope at the endpoint telemetry plug. Queries in plugs
above it are outside the request scope. Endpoint stop runs in a
`before_send` callback, with callbacks run in reverse registration order.
Queries after that callback, including those between streamed chunks, are
outside the request scope. If the error-rendered event closes the scope,
queries during error rendering are included.

A new endpoint start in the same process discards an unfinished request
scope. A request without either closing event produces no sample, which can
happen on a process exit or with Phoenix debug errors enabled. With HTTP
request metrics disabled, the scrape exclusion still applies and there is
no configured list of excluded paths.

### Local limits and buckets

Validate settings before registration. For each local metric in each registry
allow an optional positive integer series cap (default unlimited) and finite
allowlists for declared labels. Check values after conversion to their stored
text, before admission. Count distinct tuples in definition order including
default labels. Reordering labels changes nothing. All buckets of a histogram
use one slot. Admission is atomic. With two slots and three simultaneous
distinct valid writes, two succeed and one fails. Admitted tuples keep
recording at capacity. Never evict them.

Disallowed values and excess tuples create no series and consume no slot.
Follow the existing mistake rules for direct calls, telemetry and fakes.
Report only bounded reasons, never rejected values. Fakes have independent
allowances. A fresh owned registry starts empty. Leave unrelated collectors
in a borrowed registry alone.

A per-metric bucket setting replaces even an explicit definition or built-in
list. Apply the usual local histogram checks, including distinct boundaries
at the precision used in the scrape.

### Telemetry summaries

Keep skipping unselected summaries with the existing diagnostic. Select
each summary through its reporter options with explicit distribution buckets
in the output unit. Keep its event, measurement conversion, filter and tag
mapping. Missing measurements and filtered events add nothing. Export a
histogram without quantiles. For 100 and 300 ms converted to seconds, buckets
0.2, 0.5 and the automatic `+Inf` show 1, 2 and 2, with count 2 and sum 0.4.
Reject missing or invalid buckets and duplicate subscriptions for the same
exported name and event before attaching any handler.

### Private scrape listener

Open no socket by default. An optional supervised Bandit listener serves
the existing Plug for one instance at its configured path, address and port.
Accept only loopback, RFC 1918 or IPv6 unique-local addresses. Reject wildcards
and public binds. Port 0 requests an assigned port. Report the bound address
and actual port or a bounded failure by instance. Missing dependencies or
bind failures leave the app recording. Never fall back to another address
or port. Retry failed binds only on explicit restart. Stop releases the port.

GET returns scrape text and HEAD an empty body. A missing registry gives
503. Other methods and paths expose no metrics. Exclude scrapes from HTTP
instrumentation. The separate browser ingestion Plug belongs behind the
host application's protections.
