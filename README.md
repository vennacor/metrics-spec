# metrics-spec

The standard shared by Vennacor's metrics libraries. Each library is a normal
Prometheus client for its language. Libraries that follow this standard can also
share one Redis store, so a counter incremented in Django and again in a PHP
worker is one counter.

This repository holds the definition and its test fixtures. It has no library
code.

## Libraries

| Library | Language | Status against this standard |
| --- | --- | --- |
| [php-metrics](https://github.com/vennacor/php-metrics) | PHP | Follows the Redis layout from 1.0.0-rc.3 (not released yet) |
| laravel-metrics | PHP, Laravel | In progress, through php-metrics |
| django-metrics | Python, Django | Follows the Redis layout after 0.2.0 (not released yet) |

From those versions, PHP and Django can share counters and histograms. The
exception is counters made with `django_metrics.compat`, which
[php-metrics misreads](redis-layout.md). Every django-metrics CI run plays the
shared write cases with both libraries against one Redis. Earlier versions write bucket bounds differently, so do not share a
histogram with them. When you upgrade, wipe the stored metrics once, after the
last old worker has stopped.

## Contents

The parts are added as they are settled:

1. [How numbers are written](redis-layout.md#how-numbers-are-written).
2. [The Redis layout: keys, fields, labels and the layout version](redis-layout.md).
3. [Write cases: the exact Redis contents each operation must produce](redis-layout.md#write-cases).
4. The common interface, with its spelling in each language.
5. The built-in metrics: names, labels and buckets.

## Using the fixtures

Copy the fixtures into the library at a fixed commit of this repository, record
that commit beside them, and run them in the library's CI.

## License

MIT
