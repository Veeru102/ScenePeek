# Scripts

The supported local workflows are the bundled upload and verification scripts, the Scene Reel and Field Notes seeders and checkers, and the load and recovery commands documented in [local development](../docs/local-setup.md). Run scripts from the repository root unless a script specifies otherwise.

The [benchmarks guide](../docs/benchmarks.md) links the harnesses for request load, ranking parity, vector scans, image batches, and ingestion. Exact historical replay requires the corresponding source corpus, requests, or cached features. The published aggregate results and SQL plans can be inspected without that data.

The other scripts support historical research or optional offline features. Some require archived reports, model weights, external corpora, or experiment specs that are outside the public checkout. The original localization reference and temporal training code remain here because backend regression tests import them.
