# Built-in metrics

The metrics that libraries record without code in the app. The same thing has the
same name, labels and buckets in every framework, so one dashboard or alert works
for all of them.

This page is the target. [Not done yet](#not-done-yet) lists where laravel-metrics
and django-metrics still differ. A row goes away when the fix is on the library's
main branch, which can be before it is released, so check that
your version has it. elixir-metrics has only the metrics for HTTP requests and
jobs, for Phoenix and Oban.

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
| long | 0.01, 0.05, 0.1, 0.5, 1, 5, 10, 30, 60, 300, 900 |
| memory | 8000000, 16000000, 32000000, 64000000, 128000000, 256000000, 512000000, 1000000000, 2000000000, 4000000000 |
| size | 100, 400, 1600, 6400, 25600, 102400, 409600, 1638400, 6553600, 26214400, 104857600 |

"default" is the library's default list, so an app that changes that list changes
these histograms too. A metric with its own list here keeps it.

## In every framework

### HTTP requests

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `http_request_duration_seconds` | histogram | `method`, `route`, `status` | 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2, 2.5, 5, 7.5, 10 |

- `method` is `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE` or `OPTIONS`.
  Anything else is `OTHER`.
- `route` is the route's template with a leading slash, in the framework's own
  syntax, such as `/users/{user}` in Laravel or `/users/:id` in Phoenix. A request no
  route handled is `unmatched`. The requested path is never a label value.
- `status` is the response's status code.
- Scrapes of the metrics endpoint are not recorded.
- A Laravel app can add its own labels after these three. The metric then has a
  different definition and cannot be shared with an app that does not add them.

### Jobs

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `queue_job_duration_seconds` | histogram | `connection`, `queue`, `job_class`, `status` | long |
| `queue_job_wait_seconds` | histogram | `connection`, `queue`, `job_class` | 0, 1, 5, 10, 30, 60, 300, 900, 3600 |
| `queue_size` | gauge | `connection`, `queue`, `state` | |
| `queue_oldest_pending_job_age_seconds` | gauge | `connection`, `queue` | |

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

- `host` is the host in the URL, without the port.
- `method` follows the same list as for incoming requests.

### Database

| Metric | Type | Labels | Buckets |
| --- | --- | --- | --- |
| `db_queries` | histogram | `scope`, `name` | 0, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000 |
| `db_query_duration_seconds` | histogram | `scope`, `name` | 0, 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10 |

- One value per request or job: how many queries it ran, and their total time.
- `scope` is `request`, where `name` is the route, or `job`, where `name` is the
  job class.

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
| `http_request_size_bytes` | histogram | `method`, `route` | size |
| `http_response_size_bytes` | histogram | `method`, `route`, `status` | size |
| `http_requests_in_flight` | gauge | `process` | |
| `queue_jobs_in_progress` | gauge | `process`, `queue` | |
| `queue_jobs_rejected_total` | counter | `queue`, `reason` | |
| `queue_backlog_sample_up` | gauge | `connection`, `queue` | |
| `mail_failures_total` | counter | | |
| `db_errors_total` | counter | `alias`, `class` | |
| `db_connection_errors_total` | counter | `alias` | |
| `db_unapplied_migrations` | gauge | `alias` | |
| `metrics_collect_last_run_timestamp_seconds` | gauge | | |
| `metrics_storage_errors_total` | counter | | |
| `metrics_dropped_writes_total` | counter | `reason` | |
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

`metrics_dropped_writes_total` counts recorded values that were lost. `reason` is
`redis_unavailable`, `schema_conflict`, `series_limit`, `asgi_overload` or
`invalid`. Both counters about lost writes can count a loss twice when Redis does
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
| laravel-metrics | `octane_worker_requests` | No bucket at 1 |
| django-metrics | `queue_oldest_pending_job_age_seconds` | A message without a publish time, such as one sent before django-metrics was installed, counts as sent just now, so an old backlog can show an age near 0 |
| django-metrics | `http_request_duration_seconds`, `http_request_size_bytes`, `http_response_size_bytes`, `http_client_request_duration_seconds`, `http_client_connection_failures_total` | `method` can also be `TRACE` or `CONNECT` |
| django-metrics | `mail_sent_total` | No `mailable` label |
| django-metrics | `auth_events_total` | No `guard` label |

A change of labels or buckets makes the stored data of that metric unusable.
After upgrading to a version that changes one, delete that metric's stored data
once, when the last old process has stopped. Until then, the new processes'
values for that metric are dropped, so keep the time between the two short.
