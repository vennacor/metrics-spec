# Python and Django

How [the common interface](../interface.md) is written in django-metrics. A Python
library without Django is being built and will use the same spelling.

## Spelling

| Operation | Python |
| --- | --- |
| `counter` | `metrics.counter(name, help, labels)` |
| `gauge` | `metrics.gauge(name, help, labels)` |
| `histogram` | `metrics.histogram(name, help, labels, buckets)` |
| `inc`, `dec` | `metrics.inc(name, by, **labels)`, `metrics.dec(name, by, **labels)` |
| `set` | `metrics.set(name, value, **labels)` |
| `observe` | `metrics.observe(name, value, **labels)` |
| `time` | `with metrics.time(name, **labels):` or the same call as a decorator |
| `render` | The `/metrics` view |
| `flush` | Done by the middleware and the Celery integration. Elsewhere, `with metrics.buffered():` sends when the block ends, and `metrics.flush(buffer)` inside `with metrics.buffered() as buffer:` sends earlier |
| `prune` | `manage.py metrics prune --older-than 30d` |
| `forget`, `wipe` | `manage.py metrics wipe <name>`, `manage.py metrics wipe` |
| `fake` | `with metrics.fake() as fake:` or the `metrics_fake` pytest fixture |
| assertions | `fake.assert_incremented(name, by, **labels)`, `assert_set(name, value, **labels)`, `assert_observed(name, times, **labels)`, `assert_nothing_recorded()` |

In the assertions, the labels, `by` and `times` are optional and not checked when
left out. Label values are keyword arguments. The name, amount and value are
positional only, so a label can be called `name` or `value`.

Defining a metric returns a handle with the same recording operations, without the
name: `orders.inc(channel="web")`.

## Example

```python
from django_metrics import metrics

orders = metrics.counter("orders_total", "Orders placed", ["channel"])
metrics.histogram("checkout_seconds", "Checkout duration", ["method"], [0.1, 0.5, 1, 5])

orders.inc(channel="web")
metrics.inc("orders_total", 5, channel="api")

with metrics.time("checkout_seconds", method="card"):
    total = 42
```

In a test:

```python
def test_an_order_is_counted(metrics_fake):
    metrics.inc("orders_total", channel="web")

    metrics_fake.assert_incremented("orders_total", 1, channel="web")
```

## Behavior

- A mistake raises `django_metrics.MetricsError` when Django's `DEBUG` is on, and
  under `fake`.
- In production, mistakes and Redis failures are logged on the `django_metrics`
  logger.
- Under ASGI, the middleware always buffers a request's values and a background
  thread sends them. When 16 batches are waiting or being sent, or the process is shutting down,
  a batch is dropped and counted in `metrics_dropped_writes_total`.
- A client made from `REDIS_URL` sends a write once. A client the app makes itself
  and passes through `REDIS_CLIENT` may not, see [Your own Redis client](#your-own-redis-client).
- `prune` first deletes the series of gauges defined with `expires` whose time has
  passed, however short that is.
- `assert_set` passes if any value set matches, and `assert_incremented` adds
  decreases and zeros. The common interface says otherwise, and this will change.
- Python also has `remove` and `clear`, which delete one series or all series of a
  metric, and `info`.

## Your own Redis client

redis-py can send a write again when Redis does not answer in time. If Redis was
only slow, the write is then counted more than once, and the request waits for
seconds. This is what happened to one write in a test with 0.1 second timeouts, on
redis-py 5.3.1, 6.4.0, 7.1.0 and 8.2.1:

| Client | Times counted |
| --- | --- |
| `Redis.from_url(...)`, which `REDIS_URL` uses | 1 |
| `Sentinel(...).master_for(...)` | 1 |
| `Redis(...)` | 1 on 5.3.1, 4 on 6.4.0 and 7.1.0, 11 on 8.2.1 |
| `RedisCluster(...)` | 2, and 132 on 8.2.1 |

- Pass `retry=Retry(NoBackoff(), 0)` to `Redis(...)` and `RedisCluster(...)`, with
  `NoBackoff` from `redis.backoff` and `Retry` from `redis.retry`. `Redis(...)` then
  counts the write once.
- `RedisCluster(...)` still counts it twice, because its pipeline sends a failed
  command again whatever the settings. Until django-metrics prevents that, counters
  and histograms on Redis Cluster can be too high after a timeout.
- django-metrics does not check these settings.
