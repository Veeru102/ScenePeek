# Local development

Follow the [native setup](../README.md#run-locally) and keep the final demo library separate from the bundled smoke test and Field Notes comparison. Run `make seed-demo` for the bundled samples or follow the [Scene Reel instructions](../demo/scene-reel.md#run-it).

| Service | Default endpoint |
|---|---|
| API | `http://localhost:8000` |
| Frontend | `http://localhost:5173` |
| PostgreSQL | `localhost:5434` |
| Object storage | `http://localhost:9000` |

The first model-backed run downloads weights. The native API and worker can reuse cached weights. If uploads or playback fail, verify the browser can reach `S3_PUBLIC_ENDPOINT` and that its origin matches `CORS_ORIGINS`. Use the System page to inspect jobs and the failing chunk. `make down` stops Compose services while preserving named volumes.

## Tests

Start the local PostgreSQL service with pgvector. Use a disposable local instance because backend tests create and drop the database named `scenepeek_test`. The harness accepts `TEST_ADMIN_URL` if the default development instance is unavailable.

```sh
make test
make lint
(cd frontend && npm test && npm run lint && npm run build)
```

[Worker recovery checks](ingestion.md#recovery-tests) · [Load test procedure](operations.md#run-a-local-load-comparison)

## Platform limits

The native Apple Silicon setup was exercised with PostgreSQL and object storage in Docker. The full Linux ARM64 worker image failed in embedding after a clean build began transcribing. Its package audit found 439 installed files that differed from their recorded hashes, including the PyYAML extension. The corresponding API extension matched its manifest. The root cause remains unresolved. Full Docker indexing and native x86-64 compatibility remain unverified.
