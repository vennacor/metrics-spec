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
| [php-metrics](https://github.com/vennacor/php-metrics) | PHP | Follows the Redis layout from 1.0.0-rc.3 |
| laravel-metrics | PHP, Laravel | Follows the Redis layout from 1.0.0-rc.3, through php-metrics |
| django-metrics | Python, Django | Follows the Redis layout from 0.3.0 |
| [rust-metrics](https://github.com/vennacor/rust-metrics) | Rust | Not released yet. Passes the write cases on its main branch |
| [go-metrics](https://github.com/vennacor/go-metrics) | Go | Not released yet. Passes the write cases on its main branch |
| [elixir-metrics](https://github.com/vennacor/elixir-metrics) | Elixir, Phoenix | [0.1.0 on Hex](https://hex.pm/packages/vennacor_metrics/0.1.0). CI runs the write cases |

From those versions, PHP, Django and Elixir can share counters and histograms.
Rust and Go can share them from their main branches. The exception is metrics
made with `django_metrics.compat`: do not share them with PHP, Rust, Go or Elixir.
Every django-metrics CI run plays the shared write cases with the PHP and Django
libraries against one Redis. rust-metrics, go-metrics and elixir-metrics each play
them alone in their own CI.

Earlier versions write bucket bounds differently, so do not share a histogram
with them. When you upgrade, wipe the stored metrics once, after the last old
worker has stopped.

## Contents

1. [How numbers are written](redis-layout.md#how-numbers-are-written).
2. [The Redis layout: keys, fields, labels and the layout version](redis-layout.md).
3. [Write cases: the exact Redis contents each operation must produce](redis-layout.md#write-cases).
4. [The common interface: operations and behavior](interface.md).
5. [The built-in metrics: names, labels and buckets](built-in-metrics.md).
6. How each language spells the interface: [PHP and Laravel](languages/php.md),
   [Python and Django](languages/python.md), [Rust](languages/rust.md),
   [Go](languages/go.md), [Elixir](languages/elixir.md).

## Using the fixtures

Copy the fixtures into the library at a fixed commit of this repository, record
that commit beside them, and run them in the library's CI.

## License

MIT
