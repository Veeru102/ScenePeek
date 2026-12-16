# Local setup and demo

Use the native setup in the [README](../README.md) on Apple Silicon. The API and worker use cached local models when available. The bundled slides are silent and exercise visual and OCR retrieval. The [NASA montage](../demo/README.md) exercises speech and frame retrieval. The Compose configuration is for localhost.

## Worker recovery

Use a disposable local test cluster. The tests create and drop the `scenepeek_test` database. Run `make demo-recovery` to exercise a delayed checkpoint upload and recovery of unrelated expired jobs while one row is locked. The tests use PostgreSQL transactions and a controlled object store. [Checkpoint reuse tests](../backend/tests/test_index_checkpoint.py) also check that a retry can skip transcription.

## Overload

Keep the library, warmup and query order fixed. Run one API configuration at a time, with ingestion workers stopped. Start the API with `SEARCH_MAX_INFLIGHT=0 make api-dev`. In a second terminal, run

```sh
make demo-overload DEMO_RATES="12 32" DEMO_OUT=/tmp/scenepeek-unbounded.json
```

Restart the API with `SEARCH_MAX_INFLIGHT=2 make api-dev`, repeat the warmup and run

```sh
make demo-overload DEMO_RATES="12 32" DEMO_OUT=/tmp/scenepeek-capped.json
```

Compare successful p95, completed requests per second and the share of HTTP 503 responses together. Small collections may need higher arrival rates to saturate the host. This two-slot exercise differs from the [six-slot benchmark](benchmarks.md).

The [earlier walkthrough](DEMO.md) shows the recovery tests and saved overload measurements.

## Docker limitation

The cache-free Linux ARM64 API and worker images built, and the stack started with fresh PostgreSQL and storage volumes using cached model weights. The worker transcribed demo media and then failed in the embedding stage. Its PyYAML extension did not match its wheel hash, and the image contained 439 mismatches against installed package manifests. The corresponding API extension matched its manifest. These checks establish a damaged worker image. The cause of the damaged image remains unresolved.

Use the native worker instructions for the demo. Full Docker indexing and native x86-64 compatibility are unverified. The recorded benchmark measurements come from the local configuration described in the [systems report](benchmarks.md).
