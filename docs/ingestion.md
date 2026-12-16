# Ingestion and worker recovery

The browser requests a [signed upload URL](../backend/scenepeek/api/routers/videos.py), writes the media directly to object storage, and signals completion to enqueue a probe job. The [probe](../backend/scenepeek/pipeline/probe.py) inspects the file, prepares playback, and plans roughly one-minute chunks by default.

[Index jobs](../backend/scenepeek/pipeline/index.py) transcribe with Whisper, group utterances into timed segments, encode speech with BGE, read screen text with RapidOCR, and encode frames with SigLIP. Dense frame vectors are stored at roughly one-second intervals. The API can search completed chunks while other chunks are still indexing.

## Job ownership

The [queue](../backend/scenepeek/jobs/queue.py) uses PostgreSQL for idempotent enqueue, scheduling, priorities, and retry state. Workers select a job using `FOR UPDATE SKIP LOCKED` and record an owner and attempt number. Heartbeats and terminal updates are conditional on that lease. A reaper requeues expired leases or marks them dead after the retry budget is exhausted. A worker that loses its lease may still be computing, so publication has its own fence.

## Transcript checkpoints

A worker uploads its transcript under an attempt-specific object key before opening the publishing transaction. The transaction locks the job row, verifies the lease, and then writes the chunk's checkpoint pointer. The object-store request holds no database row lock. A stale upload can finish, but the stale attempt cannot change the pointer or write over the newer attempt's object.

A retry after publication can reuse the committed transcript and skip ASR. A crash between upload and publication can leave an unreferenced object and require re-running ASR. Unreferenced attempt objects stay under the video's storage prefix for deletion with the video.

## Recovery tests

Run `make demo-recovery` against a disposable local PostgreSQL instance. The [fencing tests](../backend/tests/test_fencing.py) simulate a late transcript upload and verify that a locked job does not block recovery of other jobs. The [checkpoint tests](../backend/tests/test_index_checkpoint.py) verify reuse after a retry. The test harness creates and drops `scenepeek_test`.

[Ingestion measurements](benchmarks.md#ingestion-failure-handling)
