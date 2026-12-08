"""search() must never block the event loop: model inference and the optional LLM call run off it."""

import asyncio
import time

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from scenepeek.core.config import get_settings
from scenepeek.models import Segment, Video, VideoChunk
from scenepeek.search import service
from scenepeek.search.config import SearchConfig

SLOW_S = 0.4


def _seed(engine) -> None:
    rng = np.random.default_rng(0)
    with Session(engine) as s:
        v = Video(title="v", original_key="k", status="ready")
        s.add(v)
        s.flush()
        c = VideoChunk(video_id=v.id, index=0, start_s=0, end_s=300, status="done")
        s.add(c)
        s.flush()
        for i in range(30):
            s.add(
                Segment(
                    video_id=v.id,
                    chunk_id=c.id,
                    index=i,
                    start_s=i * 10.0,
                    end_s=i * 10.0 + 10,
                    text=f"segment {i}",
                    text_embedding=rng.standard_normal(384).astype(np.float32).tolist(),
                )
            )
        s.commit()


def test_slow_rerank_and_llm_do_not_stall_the_event_loop(engine, test_db_url, monkeypatch):
    _seed(engine)
    import scenepeek.ml.llm as llm
    import scenepeek.ml.reranker as reranker

    def slow_rerank(query, passages, model_name=None):
        time.sleep(SLOW_S)  # stands in for a CPU cross-encoder pass
        return np.zeros(len(passages), dtype=np.float32)

    def slow_decompose(query):
        time.sleep(SLOW_S)  # stands in for an Ollama round trip
        return None

    monkeypatch.setattr(reranker, "rerank_scores", slow_rerank)
    monkeypatch.setattr(llm, "decompose", slow_decompose)
    monkeypatch.setattr(get_settings(), "ollama_enabled", True)
    monkeypatch.setattr(service, "_encode", lambda p, on, tm=None: {"text": np.ones(384, dtype=np.float32)})
    cfg = SearchConfig(lanes={"text": 1.0}, router="fixed", rerank=True, rerank_top_k=10)

    async def go():
        aeng = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
        monkeypatch.setattr(service, "get_sessionmaker", lambda: async_sessionmaker(aeng))
        gaps: list[float] = []
        done = asyncio.Event()

        async def ticker():
            last = time.perf_counter()
            while not done.is_set():
                await asyncio.sleep(0.005)
                now = time.perf_counter()
                gaps.append(now - last)
                last = now

        async def one_search():
            async with AsyncSession(aeng) as s:
                try:
                    return await service.search(s, "segment", service.SearchOptions(limit=3, config=cfg))
                finally:
                    done.set()

        t0 = time.perf_counter()
        res, _ = await asyncio.gather(one_search(), ticker())
        elapsed = time.perf_counter() - t0
        await aeng.dispose()
        return res, gaps, elapsed

    res, gaps, elapsed = asyncio.run(go())
    assert len(res.hits) == 3 and "rerank" in res.timings_ms
    assert elapsed >= 2 * SLOW_S  # both slow stages really ran...
    assert max(gaps) < 0.1  # ...yet the loop kept ticking (blocking would show a ~0.4 s gap)
