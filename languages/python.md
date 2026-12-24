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
- `prune` first deletes the series of gauges defined with `expires` whose time has
  passed, however short that is.
- `assert_set` passes if any value set matches, and `assert_incremented` adds
  decreases and zeros. The common interface says otherwise, and this will change.
- Python also has `remove` and `clear`, which delete one series or all series of a
  metric, and `info`.
