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
| `flush` | Done by the middleware and the Celery integration |
| `prune` | `manage.py metrics prune --older-than 30d` |
| `forget`, `wipe` | `manage.py metrics wipe <name>`, `manage.py metrics wipe` |
| `fake` | `with metrics.fake() as fake:` or the `metrics_fake` pytest fixture |
| assertions | `fake.assert_incremented(name, by, **labels)`, `assert_set(name, value, **labels)`, `assert_observed(name, times, **labels)`, `assert_nothing_recorded()` |

Label values are keyword arguments. The name, amount and value are positional
only, so a label can be called `name` or `value`.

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
- Python also has `remove` and `clear`, which delete one series or all series of a
  metric, and `info`.
