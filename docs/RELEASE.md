# Local setup and demo

Use the native setup in the [README](../README.md) on Apple Silicon. The API and worker use cached local models when available. The bundled slides are silent and exercise visual and OCR retrieval. The [NASA montage](../demo/README.md) exercises speech and frame retrieval. The Compose configuration is for localhost.

Run `make demo-recovery` with PostgreSQL running to replay the checkpoint and lease failure tests. Run `make demo-overload DEMO_RATES="12 32"` with the same corpus under each API configuration. Restart with `SEARCH_MAX_INFLIGHT=0 make api-dev` for the unbounded arm and `SEARCH_MAX_INFLIGHT=2 make api-dev` for the capped arm. Use distinct `DEMO_OUT` paths. The small demo corpus may need a higher arrival rate to saturate your machine. [Published benchmark conditions](PHASE6_REPORT.md)

## Docker limitation

The cache-free Linux ARM64 API and worker images built, and the stack started with fresh PostgreSQL and storage volumes using cached model weights. The worker transcribed demo media and then failed in the embedding stage. Its PyYAML extension did not match its wheel hash, and the image contained 439 mismatches against installed package manifests. The corresponding API extension matched its manifest. These checks establish a damaged worker image. The cause of the damaged image remains unresolved.

Use the native worker instructions for the demo. Full Docker indexing and native x86-64 compatibility are unverified. The recorded benchmark measurements come from the local configuration described in the [systems report](PHASE6_REPORT.md).
