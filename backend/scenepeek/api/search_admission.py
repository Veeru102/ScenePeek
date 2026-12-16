"""Bound concurrent search work before acquiring inference or database resources."""

from collections.abc import AsyncIterator

from fastapi import HTTPException

from scenepeek.core.config import get_settings
from scenepeek.core.metrics import SEARCH_ACTIVE, SEARCH_REJECTED


class SearchAdmission:
    def __init__(self) -> None:
        self.active = 0

    async def slot(self) -> AsyncIterator[None]:
        limit = get_settings().search_max_inflight
        # FastAPI runs this dependency in the request event loop. The slot check and
        # increment have no suspension point, so concurrent tasks cannot over-admit.
        if limit and self.active >= limit:
            SEARCH_REJECTED.inc()
            raise HTTPException(503, "Search is at capacity", headers={"Retry-After": "1"})
        self.active += 1
        SEARCH_ACTIVE.inc()
        try:
            yield
        finally:
            self.active -= 1
            SEARCH_ACTIVE.dec()


admission = SearchAdmission()
