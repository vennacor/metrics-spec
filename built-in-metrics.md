# Built-in metrics

The metrics that libraries record without code in the app. The same thing has the
same name, labels and buckets in every framework, so one dashboard or alert works
for all of them.

This page is the target. [Not done yet](#not-done-yet) lists where laravel-metrics
and django-metrics still differ. A row goes away when the fix is on the library's
main branch, which can be before it is released, so check that
your version has it. See [Elixir](languages/elixir.md#built-in-metrics) for
what ships in 0.1.0. The extensions below are opt-in targets. Moving
Django metrics into shared tables leaves their settings and defaults unchanged.

## Rules

- Every group is off until the app turns it on. The two counters Django keeps
  about its own lost writes are always on.
- Names below are without the namespace. Labels are in order, and default labels
  come after them.
- A framework that has no value for a label records an empty string. It never
  leaves the label out, because that would make a different metric.
- A framework leaves out a value it cannot measure. It does not record a zero.
- A new built-in metric is added here first. If two frameworks can measure it,
  it goes in the shared tables.
- Label values never hold arguments, query strings, record ids, email addresses or
  full URLs. `host` is the exception for IP addresses, when the app calls one
  directly. `process` holds a host name and process id unless the app sets it.

Bucket lists used more than once:

| Name | Buckets |
| --- | --- |
| default | 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10 |
| queries | 0, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000 |
| database | 0, 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10 |
| long | 0.01, 0.05, 0.1, 0.5, 1, 5, 10, 30, 60, 300, 900 |
| memory | 8000000, 16000000, 32000000, 64000000, 128000000, 256000000, 512000000, 1000000000, 2000000000, 4000000000 |
| size | 100, 400, 1600, 6400, 25600, 102400, 409600, 1638400, 6553600, 26214400, 104857600 |

"default" is the library's default list, so an app that changes that list changes
these histograms too. A metric with its own list here keeps it.
An explicit override for one histogram replaces its entire list, including
for HTTP latency. No other histogram changes. Use finite, strictly increasing
boundaries in the metric's unit. The library adds `+Inf`.

## In every framework

### HTTP requests

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `http_request_duration_seconds` | histogram | `method`, `route`, `status` | 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2, 2.5, 5, 7.5, 10 |
| `http_request_size_bytes` | histogram | `method`, `route` | size |
| `http_response_size_bytes` | histogram | `method`, `route`, `status` | size |
| `http_request_outcomes_total` | counter | `method`, `route`, `status_class`, `outcome` | |

- `method` is `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE` or `OPTIONS`.
  Anything else is `OTHER`.
- `route` is the route's template with a leading slash, in the framework's own
  syntax, such as `/users/{user}` in Laravel or `/users/:id` in Phoenix. A request no
  route handled is `unmatched`. The requested path is never a label value.
- `status` is the response's status code.
- Scrapes of the metrics endpoint are not recorded.
- A Laravel app can add its own labels after these three. The metric then has a
  different definition and cannot be shared with an app that does not add them.

The extensions follow the duration metric's exclusions. At response start
observe each known body length once in bytes, excluding headers and framing.
Use a valid Content-Length for request size. Without one omit the request
sample even on a GET with no body. For responses use the available body
or a valid declared length without reading a stream.
Omit unknown lengths independently. HEAD responses and statuses that forbid
a body contribute zero even with a length header. Django currently measures
the prepared response, which can include a body later suppressed by the server.

Count one outcome per request with an observed terminal signal. Combine
stop and error notifications for the same request. If the response started
before any failure, keep `response` even after a later exception. Otherwise
classify the failure that ended processing, even if the framework then
renders an error page. An explicit timeout before response start always gives `timeout`.
For other exceptions use `pre_route_error` before dispatch and `error` after
dispatch. Use `unmatched` without a route. Take `status_class` from the known
status including an error renderer's status (`1xx` through `5xx`, empty if
unknown). A failure without a response supplies no response bytes.

| Terminal signals | Outcome | Status class |
| --- | --- | --- |
| Unmatched 404 | response | 4xx |
| Ordinary 500, then raise | response | 5xx |
| Raise before dispatch, then render 500 | pre_route_error | 5xx |
| Timeout before dispatch, no status | timeout | empty |

Business outcomes belong in app-defined counters with finite values.

In Elixir the proposed [endpoint selector and plain Plug wrapper](languages/elixir.md#request-selection-and-plain-plug)
use the existing local duration histogram. The selector also governs Phoenix
response sizes, outcomes and request-scoped Ecto measurements. A Phoenix
start inside the wrapper takes precedence, even when selection rejects it.

### Jobs

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `queue_job_duration_seconds` | histogram | `connection`, `queue`, `job_class`, `status` | long |
| `queue_job_wait_seconds` | histogram | `connection`, `queue`, `job_class` | 0, 1, 5, 10, 30, 60, 300, 900, 3600 |
| `queue_size` | gauge | `connection`, `queue`, `state` | |
| `queue_oldest_pending_job_age_seconds` | gauge | `connection`, `queue` | |
| `queue_backlog_sample_up` | gauge | `connection`, `queue` | |

- `connection` is the configured name of the queue connection in Laravel, `celery`
  for Celery, and the backend's alias for Django's own tasks. For Oban it is `oban`,
  or the instance's name if the app gave it another one, such as `MyApp.Oban`.
- `job_class` is the class, the task name or the Oban worker.
- `status` is `processed`, `released` (it will run again) or `failed`. Celery also
  has `time_limit` and `revoked`. A task revoked before it started is recorded
  with a duration of 0. For Oban, a snoozed attempt is `released`, and a discarded or
  cancelled one is `failed`.
- The wait is measured from dispatch, or from the end of the job's delay, to the
  start of the first attempt. Later attempts are not recorded.
- `state` is `pending`, `delayed` or `reserved`, as far as the queue reports them.
  Celery reports only `pending`. For Oban, `available` is `pending`, `executing` is
  `reserved`, and `scheduled`, `retryable` and `suspended` are `delayed`.
- `queue_size` and `queue_oldest_pending_job_age_seconds` are a separate group,
  because the app has to name the queues.

For each configured queue, `queue_backlog_sample_up` is 1 after a complete
sample and 0 after a failed one. Before the first attempt it is absent.
Completeness covers supported values only. An empty queue has up 1,
depth 0 and oldest age 0 where measurable. Omit age on unsupported
brokers, including non-Redis Celery brokers. On failure Django omits
depth and age. Oban keeps the previous snapshot, absent before first success.
A stopped sampler can leave up at 1. Check [freshness](#scheduled-gauges) too.

### Scheduled tasks

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `schedule_task_duration_seconds` | histogram | `task` | long |
| `schedule_task_runs_total` | counter | `task`, `status` | |
| `schedule_task_last_success_timestamp_seconds` | gauge | `task` | |

- `task` is a name for the task without its arguments.
- `status` is `success`, `failed` or `skipped`. Celery does not report skipped
  runs. Laravel leaves out a run that another server took.
- A run whose duration is unknown is counted without a duration. In Laravel these
  are tasks that run in the background, and some failures.
- Celery records only tasks that Celery beat sent, once they succeed or fail. A
  retry is not recorded.

### Outgoing HTTP requests

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `http_client_request_duration_seconds` | histogram | `host`, `method`, `status` | default |
| `http_client_connection_failures_total` | counter | `host`, `method` | |
| `http_client_attempts_total` | counter | `host`, `method`, `operation`, `outcome` | |
| `http_client_retries_total` | counter | `host`, `method`, `operation` | |

- `host` is the host in the URL, without the port.
- `method` follows the same list as for incoming requests.

For the optional Req integration, one logical request runs from call entry
to the final result, including waits and redirects. Observe the existing
duration once in seconds for a final HTTP response, with its numeric status.
A final transport failure or timeout increments the existing failure
counter once and has no response duration. Use the original host and method
for both and for retries. Count a retry only when another attempt starts
because of a retry decision. Pagination starts a new call.

Count each completed transport attempt on its actual host and method.
For Req, allowlist destinations on all these metrics and map unknown hosts
to `other`. Use an app allowlist for the logical operation (`other` on a
miss, empty if disabled). Never include credentials, headers or error text.
Attempt outcomes are the numeric response status, `rate_limited` for 429
or explicitly classified 403, `timeout` for an explicit timeout, and
`transport_error` for other transport failures. Omit unobserved attempts.

| Call | Attempts | Retries | Duration samples | Connection failures |
| --- | --- | --- | --- | --- |
| GET 429 in 10 ms, wait 50 ms, 200 in 20 ms | 2 (one limited) | 1 | 1 at 0.08 s | 0 |
| Refused then 200 | 2 | 1 | 1 | 0 |
| Refused POST, no retry | 1 | 0 | 0 | 1 |
| Redirect then 200 | 2 | 0 | 1 | 0 |

### Database

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `db_queries` | histogram | `scope`, `name` | queries |
| `db_query_duration_seconds` | histogram | `scope`, `name` | database |
| `db_query_phase_seconds` | histogram | `scope`, `name`, `phase` | database |
| `db_rows` | histogram | `scope`, `name` | queries |
| `db_query_contributors` | histogram | `scope`, `name`, `field` | queries |

Observe once per completed operation, from entry to return or failure.
For Phoenix Ecto requests, the window instead opens at
`[:phoenix, :endpoint, :start]` and closes at the first
`[:phoenix, :endpoint, :stop]` or `[:phoenix, :error_rendered]` for the
open request in the same process. Ignore terminal events without an open
request. With endpoint selection, a rejected terminal closes the request
without recording it. The endpoint stop runs before the response is sent. Queries after
the closing event fall outside the request scope. A nested scope still
closes at its own exit and does not restore an already closed request.
Use `unmatched` when no route was resolved. Skip metrics scrapes and
paths excluded by the HTTP request settings.

Use `request` with the route, `job` with the job class or `callback` with
a configured operation name from a finite list. Never label by SQL, binds,
sources or results. Record query count and total database seconds. With
Ecto count every query event including transactions and failures across
configured repo prefixes once. Omit the total if any event lacks total time.
Attribute each event to the innermost active scope. Ecto uses the current
BEAM process only, ignoring unscoped events and spawned work without its
own scope. Restore the parent on any exit and discard unfinished scopes at
the next root start. Django follows the request or task context, including
queries from async views run in threads.

For each phase (`queue`, `execution`, `decode`) sum known times converted
from native units to seconds. Ecto uses `queue_time`, `query_time` and
`decode_time` respectively, with `total_time` for the total and `num_rows`
for row counts. Sum known row counts separately. For each
field (the three phases and `rows`) observe the number of contributing
events, including measured zeros. Omit a subtotal with no contributors.
These breakdowns never replace or add to the reported total.

| Operation | `db_queries` | Total seconds | Decode seconds | Decode contributors |
| --- | --- | --- | --- | --- |
| No queries | 0 | 0 | absent | 0 |
| Three totals of 10 ms, decode 2 ms, missing, 0 ms | 3 | 0.03 | 0.002 | 2 |
| Outer request, one 4 ms query before and one after callback | 2 | 0.008 | absent | 0 |
| Nested callback, one 5 ms query with zero decode | 1 | 0.005 | 0 | 1 |

### Cache, errors, mail, models and sign-in

| Metric | Type | Labels |
| --- | --- | --- |
| `cache_requests_total` | counter | `store`, `result` |
| `exceptions_total` | counter | `class` |
| `log_messages_total` | counter | `level` |
| `mail_sent_total` | counter | `mailable` |
| `model_events_total` | counter | `model`, `event` |
| `auth_events_total` | counter | `guard`, `event` |

- `result` is `hit` or `miss`.
- `class` is the full class name in the language's own syntax.
- `level` is the logging library's level name in lower case.
- `mailable` is the class that built the message, or `other` when Laravel mail has
  none. Django mail has no such class, so it is empty.
- `model` is the framework's name for the model. `event` is `created`, `updated`
  or `deleted`.
- `guard` is the Laravel guard. Django has none, so it is empty.
- The auth `event` is `login`, `logout`, `failed`, `lockout` or `password_reset`.
  Django reports no password resets, and reports lockouts through django-axes.

### Scheduled gauges

Recorded whenever the app has gauges that are collected on a schedule.

| Metric | Type | Labels |
| --- | --- | --- |
| `metrics_collect_last_success_timestamp_seconds` | gauge | `gauge` |
| `metrics_collect_failures_total` | counter | `gauge` |

Use a fixed `gauge` name per scheduled collector. For Oban use
`queue_sizes:<connection>`, and for application samplers use distinct
configured names. Only a complete successful collection and publication
advances its Unix timestamp in seconds. Until then the timestamp is absent.
Count each failed run once per affected collector, including partial runs
and missing connections. A healthy connection advances independently.
For Oban publish the whole connection together or retain its last values
and mark its queues down. Recovery replaces the snapshot.

Across pods choose the latest complete sample per connection within the
dashboard's freshness window. A zero at time 120 beats three jobs at 105.
At time 160 with a 30 second window both are stale and depth is unknown.

### Lost writes

| Metric | Type | Labels |
| --- | --- | --- |
| `metrics_dropped_writes_total` | counter | `reason` |

Count each discarded observation once. Use `invalid` for invalid input
including rejected label values, `series_limit` for a full registry allowance,
`schema_conflict` for incompatible definitions and `redis_unavailable` only
when a write is lost. Django also uses `asgi_overload`. For a partially
published batch use `partial_write` per lost value without a more specific
reason. Use `callback` once per failed recording callback when individual
losses are unknown. Log throttling never reduces counts. A missed collection
or retained write adds nothing. Exempt this diagnostic from local caps and
never report a failure to write it through itself.

### Browser readiness and recovery

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `browser_ready_seconds` | histogram | `page` | long |
| `browser_recovery_seconds` | histogram | `page` | long |
| `browser_events_total` | counter | `page`, `event` | |
| `browser_transport_attempts_total` | counter | `page`, `kind`, `outcome` | |

Use configured page names only. Start once at visible navigation and finish
at the first visible render of the current page that the app declares ready.
After readiness, the first observed disconnect starts an outage and counts
one `disconnect`. Finish recovery only on a current ready render after
reconnection. Measure elapsed monotonic seconds once per completed interval.
A transport success alone cannot finish either timer.

Count each observed join or reconnect attempt at completion (`kind` is
`join` or `reconnect`, `outcome` is `success` or `failure`). Count
`first_failure` once on the first failed attempt in each pending interval.
Two failed reconnects followed by success and a ready render give three
attempts, one first failure and one recovery from the original disconnect.
Hiding or replacing the page ends a pending interval with one `abandoned`
event and no duration. Ignore late completions, duplicates, hidden work
and synthetic visits. Never resume a hidden interval.

Accept reports only through an opt-in endpoint under the app's session,
consent and request protections. Reject unknown dimensions, extra tags,
oversized payloads and nonfinite or out-of-range durations (0 through
900 seconds inclusive). No URLs, identities, page text or raw errors.
Send asynchronously. Missing reports produce no samples.

## Phoenix LiveView

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `live_view_callback_duration_seconds` | histogram | `view`, `phase`, `callback`, `action`, `outcome` | default |
| `live_view_join_attempts_total` | counter | `view`, `kind`, `outcome` | |

Use the view module. Time each observed `mount`, `handle_params`,
`handle_event` or `render` from entry to return (`success`) or exception
(`failure`) once. Phase is `disconnected` for static work or `connected`
for live work. Only `handle_event` uses an action, from a finite app
allowlist with `other` for misses. Otherwise leave it empty. Exclude socket
IDs and payloads. A 50 ms request containing a 10 ms disconnected mount
records 0.05 and 0.01 seconds separately. A connected mount adds only a
callback observation. Each render has its own timing.

Count confirmed server attempts at success or failure using the browser
kind and outcome values. Require an explicit signal distinguishing a join
from a reconnect. A connected mount alone proves neither. Leave missing
events out and measure browser recovery separately.

## Laravel only

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `queue_failed_jobs` | gauge | | |
| `notifications_total` | counter | `notification`, `channel`, `status` | |
| `http_request_peak_memory_bytes` | histogram | `route` | memory |
| `queue_job_peak_memory_bytes` | histogram | `connection`, `queue`, `job_class` | memory |
| `artisan_command_duration_seconds` | histogram | `command`, `status` | long |
| `octane_worker_starts_total` | counter | | |
| `octane_worker_requests` | histogram | | 1, 10, 50, 100, 250, 500, 1000, 5000, 10000 |
| `octane_worker_memory_bytes` | histogram | | memory |
| `livewire_call_duration_seconds` | histogram | `component`, `method` | default |
| `horizon_supervisors` | gauge | `status` | |
| `horizon_queue_wait_seconds` | gauge | `queue` | |
| `horizon_queue_processes` | gauge | `queue` | |

- The status of a notification is `sent` or `failed`, of a command `success` or
  `failed`, and of a Horizon supervisor `running` or `paused`.

## Django only

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `http_requests_in_flight` | gauge | `process` | |
| `queue_jobs_in_progress` | gauge | `process`, `queue` | |
| `queue_jobs_rejected_total` | counter | `queue`, `reason` | |
| `mail_failures_total` | counter | | |
| `db_errors_total` | counter | `alias`, `class` | |
| `db_connection_errors_total` | counter | `alias` | |
| `db_unapplied_migrations` | gauge | `alias` | |
| `metrics_collect_last_run_timestamp_seconds` | gauge | | |
| `metrics_storage_errors_total` | counter | | |
| `process_last_seen_timestamp_seconds` | gauge | `process`, `role` | |
| `process_cpu_seconds_total` | gauge | `process` | |
| `process_resident_memory_bytes` | gauge | `process` | |
| `process_virtual_memory_bytes` | gauge | `process` | |
| `process_open_fds` | gauge | `process` | |
| `process_max_fds` | gauge | `process` | |
| `process_start_time_seconds` | gauge | `process` | |
| `python_gc_collections_total` | gauge | `process`, `generation` | |
| `python_info` | gauge | `process`, `implementation`, `version` | |
| `build_info` | gauge | `django_version`, `python_version` and the app's own, sorted by name | |

Django's `metrics_storage_errors_total` and [lost writes](#lost-writes)
counter can count a loss twice when Redis does
not answer in time. Other counters can too if the Redis client repeats writes, see
[Buffering](interface.md#buffering).

`reason` on `queue_jobs_rejected_total` is `unknown`, for a task the worker does
not know, or `rejected`. `role` is `web`, `celery_worker`, `celery_beat` or
`other`.

`process` tells the processes behind one scrape apart. The process and Python
metrics are gauges because each process stores its own total.

## Not done yet

Until these are done, do not share these metrics between a Laravel and a Django
app. If the two apps use one prefix and namespace, turn the group on in one of
them only.

| Library | Metric | Today |
| --- | --- | --- |
| laravel-metrics, django-metrics | `queue_job_duration_seconds`, `queue_job_wait_seconds` | No `connection` label |
| laravel-metrics | `queue_job_peak_memory_bytes` | No `connection` label |
| laravel-metrics, django-metrics | `http_request_duration_seconds` | Uses the default list, which has no bucket at 2 |
| laravel-metrics, django-metrics | `queue_job_wait_seconds`, `db_queries`, `db_query_duration_seconds` | No bucket at 0 |
| laravel-metrics, django-metrics | `db_query_duration_seconds` | Uses the default list, so an app that changes that list changes this metric too |
| django-metrics | `queue_job_wait_seconds` | For Django's own tasks, a deferred task's delay counts as waiting |
| laravel-metrics | `http_client_request_duration_seconds`, `http_client_connection_failures_total` | Counts individual retry attempts, so a recovered failure can still increment the counter |
| django-metrics | `http_client_request_duration_seconds`, `http_client_connection_failures_total` | Instruments each requests Session.send call, so redirect hops can contribute extra observations |
| laravel-metrics | `octane_worker_requests` | No bucket at 1 |
| django-metrics | `queue_oldest_pending_job_age_seconds` | A message without a publish time, such as one sent before django-metrics was installed, counts as sent just now, so an old backlog can show an age near 0 |
| django-metrics | `http_request_duration_seconds`, `http_request_size_bytes`, `http_response_size_bytes`, `http_client_request_duration_seconds`, `http_client_connection_failures_total` | `method` can also be `TRACE` or `CONNECT` |
| django-metrics | `mail_sent_total` | No `mailable` label |
| django-metrics | `auth_events_total` | No `guard` label |

A change of labels or buckets makes the stored data of that metric unusable.
After upgrading to a version that changes one, delete that metric's stored data
once, when the last old process has stopped. Until then, the new processes'
values for that metric are dropped, so keep the time between the two short.
