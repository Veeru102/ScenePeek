# Concurrency and operations

[Search admission](../backend/scenepeek/api/search_admission.py) bounds active HTTP searches per API process. The default is six. If no slot is available, the API responds with HTTP 503 and `Retry-After: 1` before creating a search database session or submitting inference. The limit does not coordinate across API replicas.

The [search service](../backend/scenepeek/search/service.py) sends encoding to a dedicated worker thread so synchronous model calls do not block the API event loop. Once encoding finishes, an async task group fans out the enabled candidate queries. Each lane opens its own session. If a lane fails, the task group cancels and joins its siblings before the request releases its admission slot.

The Search page's Engineering panel reports candidate counts and stage durations, including encoder queue time. The System page reports worker and job activity. Prometheus metrics are exposed at `/metrics`. Run `make observability` to start the optional Prometheus and Grafana services from the [observability configuration](observability/).

## Run a local load comparison

Use the same library, warmup, and query order for both runs. Stop ingestion workers and run only one API configuration at a time. Start the API with `SEARCH_MAX_INFLIGHT=0 make api-dev`. In a second terminal run:

```sh
make demo-overload DEMO_RATES="12 32" DEMO_OUT=/tmp/scenepeek-unbounded.json
```

Restart the API with `SEARCH_MAX_INFLIGHT=2 make api-dev`, repeat the warmup, and run:

```sh
make demo-overload DEMO_RATES="12 32" DEMO_OUT=/tmp/scenepeek-capped.json
```

Compare successful p95, successful requests per second, and HTTP 503 share together. A small library or a faster host may need higher offered rates. This uses two slots to make load shedding easier to observe. The [recorded experiment](benchmarks.md#concurrent-search-and-overload-behavior) measured six slots on a different library.
