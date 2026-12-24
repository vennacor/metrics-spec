# PHP and Laravel

How [the common interface](../interface.md) is written in
[php-metrics](https://github.com/vennacor/php-metrics) and laravel-metrics.

## Spelling

| Operation | PHP |
| --- | --- |
| `counter` | `$metrics->counter($name, $help, $labels)` |
| `gauge` | `$metrics->gauge($name, $help, $labels)` |
| `histogram` | `$metrics->histogram($name, $help, $labels, $buckets)` |
| `inc`, `dec` | `$metrics->inc($name, $labels, by: 1)`, `$metrics->dec($name, $labels, by: 1)` |
| `set` | `$metrics->set($name, $value, $labels)` |
| `observe` | `$metrics->observe($name, $value, $labels)` |
| `time` | `$metrics->time($name, $closure, $labels)`, which returns what the closure returns |
| `render` | `$metrics->render()` |
| `flush` | `$metrics->flush()` |
| `prune` | `$metrics->prune($seconds)`, or `php artisan metrics:prune --older-than=30d` in Laravel |
| `forget`, `wipe` | `$metrics->forget($name)`, `$metrics->wipe()` |
| `fake` | `$metrics->fake()` |
| assertions | `$metrics->assertIncremented($name, $labels, $by)`, `assertSet($name, $value, $labels)`, `assertObserved($name, $labels, $times)`, `assertNothingRecorded()` |

Label values are an array keyed by label name. `by` is 1 for `inc` and `dec`
unless given. In the assertions, `$labels`, `$by` and `$times` are optional and
not checked when left out.

`$metrics` is a `Vennacor\Metrics\Registry`. In Laravel, call the same recording
and testing operations on the `Vennacor\Metrics\Facades\Metrics` facade.

## Example

```php
use Vennacor\Metrics\Registry;

$metrics = Registry::connect($redis, [
    'namespace' => 'shop',
    'prefix' => 'shop_metrics_',
    'default_labels' => ['environment' => 'production'],
]);

$metrics->counter('orders_total', 'Orders placed', ['channel']);
$metrics->histogram('checkout_seconds', 'Checkout duration', ['method'], [0.1, 0.5, 1, 5]);

$metrics->inc('orders_total', ['channel' => 'web']);
$metrics->inc('orders_total', ['channel' => 'api'], by: 5);
$total = $metrics->time('checkout_seconds', fn () => 42, ['method' => 'card']);

echo $metrics->render();
```

In a test:

```php
$metrics->fake();
$metrics->counter('orders_total', 'Orders placed', ['channel']);

$metrics->inc('orders_total', ['channel' => 'web']);

$metrics->assertIncremented('orders_total', ['channel' => 'web'], by: 1);
```

## Behavior

- A mistake throws `Vennacor\Metrics\MetricsException` when the `strict` setting is
  on. Laravel turns it on in the `local` and `testing` environments.
- In production, mistakes and Redis failures go to the `report` callback, or to
  PHP's error log without one. Laravel sends them to its exception handler.
- Install APCu on servers that run PHP-FPM. With it, all workers on a server share
  the pause after a Redis failure and the limit of one report an hour. Without it,
  PHP-FPM forgets both after each request, so during an outage every request waits
  for the timeout and reports again.
- Give the Redis client short timeouts. php-metrics uses the client the app
  passes. Laravel copies the app's `default` connection with its timeouts. To set
  others, define a Redis connection named `metrics`.
- Laravel's Redis connection may add its own prefix to every key. Set it to an
  empty string to share a store with another library.
- A label name listed twice, and `le` as a default label, are not refused yet.
- An enum used as a label value must be a backed enum.
- An empty namespace is not supported yet. php-metrics refuses it, and Laravel
  exports `orders_total` as `_orders_total`.
- PHP also has `replace`, which sets every series of a gauge at once and deletes
  the others, whichever app wrote them.
