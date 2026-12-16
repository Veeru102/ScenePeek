"""Local HTTP benchmark with closed-loop clients or fixed-rate arrivals."""

import argparse
import asyncio
import json
import platform
import random
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUERIES = ROOT / "demo/queries.json"
REPORT = ROOT / "eval/results/heldout/p2_heldout_qvh_a.json"


def percentile(values, p):
    ordered = sorted(values)
    if not ordered:
        return None
    index = (len(ordered) - 1) * p
    left = int(index)
    right = min(left + 1, len(ordered) - 1)
    return round(ordered[left] + (index - left) * (ordered[right] - ordered[left]), 3)


def distribution(values):
    return {
        "p50": percentile(values, 0.5),
        "p95": percentile(values, 0.95),
        "p99": percentile(values, 0.99),
        "n": len(values),
    }


async def run_arm(client, queries, concurrency, samples, rate=None):
    completed = []
    start = perf_counter()

    async def request(n, scheduled=None):
        if scheduled is not None:
            await asyncio.sleep(max(0, scheduled - perf_counter()))
        before = perf_counter() if scheduled is None else scheduled
        try:
            response = await client.post(
                "/api/search", json={"q": queries[n % len(queries)], "limit": 10}
            )
            elapsed = (perf_counter() - before) * 1000
            timings = response.json()["timings_ms"] if response.is_success else {}
            completed.append((response.status_code, elapsed, timings))
        except httpx.HTTPError:
            completed.append(("transport_error", (perf_counter() - before) * 1000, {}))

    async def worker(index):
        for n in range(index, samples, concurrency):
            await request(n)

    async def health():
        elapsed = []
        while len(completed) < samples:
            before = perf_counter()
            response = await client.get("/health")
            response.raise_for_status()
            elapsed.append((perf_counter() - before) * 1000)
            await asyncio.sleep(0.1)
        return elapsed

    requests = (
        [request(n, start + n / rate) for n in range(samples)]
        if rate
        else [worker(i) for i in range(concurrency)]
    )
    probes, *_ = await asyncio.gather(health(), *requests)
    seconds = perf_counter() - start
    status = Counter(code for code, _, _ in completed)
    stages = defaultdict(list)
    for _, _, timings in completed:
        for key, value in timings.items():
            stages[key].append(value)
    return {
        "concurrency": concurrency,
        "offered_rps": rate,
        "samples": samples,
        "status": dict(status),
        "successful_rps": status.get(200, 0) / seconds,
        "success_ms": distribution([ms for code, ms, _ in completed if code == 200]),
        "rejected_ms": distribution([ms for code, ms, _ in completed if code == 503]),
        "health_ms": distribution(probes),
        "stages_ms": {name: distribution(ms) for name, ms in stages.items()},
    }


async def main(args, revision):
    if args.query_file:
        queries = json.loads(args.query_file.read_text())
    else:
        queries = json.loads(DEFAULT_QUERIES.read_text())
    random.Random(6).shuffle(queries)
    async with httpx.AsyncClient(
        base_url=args.url, timeout=120, limits=httpx.Limits(max_connections=100)
    ) as client:
        for query in queries[:6]:
            (
                await client.post("/api/search", json={"q": query, "limit": 10})
            ).raise_for_status()
        runs = []
        for run in range(args.repetitions):
            for c in args.rates or args.concurrency:
                if args.rates:
                    result = await run_arm(client, queries, None, args.samples, rate=c)
                else:
                    result = await run_arm(client, queries, c, max(args.samples, c))
                result["repetition"] = run + 1
                runs.append(result)
                print(
                    f"load={c} accepted={result['status'].get(200, 0)}/{result['samples']} "
                    f"503={result['status'].get(503, 0)} goodput={result['successful_rps']:.1f}/s "
                    f"successful p95={result['success_ms']['p95']} ms",
                    flush=True,
                )
    args.output.write_text(
        json.dumps(
            {
                "revision": revision,
                "platform": platform.platform(),
                "run_label": args.label,
                "runs": runs,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--label", required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8018")
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--concurrency", default=[1, 4, 12, 32], type=int, nargs="+")
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--query-file", type=Path)
    parser.add_argument("--rates", type=float, nargs="+")
    parser.add_argument("--server-revision")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    args = parser.parse_args()
    asyncio.run(main(args, args.server_revision or revision))
