import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from scenepeek.api import search_admission
from scenepeek.search.service import _join_lanes


@pytest.mark.asyncio
async def test_admission_releases_failed_and_cancelled_requests(monkeypatch):
    monkeypatch.setattr(search_admission, "get_settings", lambda: SimpleNamespace(search_max_inflight=1))
    gate = search_admission.SearchAdmission()
    first = gate.slot()
    await anext(first)
    with pytest.raises(HTTPException) as rejected:
        await anext(gate.slot())
    assert rejected.value.status_code == 503
    assert rejected.value.headers == {"Retry-After": "1"}
    with pytest.raises(asyncio.CancelledError):
        await first.athrow(asyncio.CancelledError())
    assert gate.active == 0
    second = gate.slot()
    await anext(second)
    await second.aclose()
    assert gate.active == 0


@pytest.mark.asyncio
async def test_failed_candidate_lane_does_not_outlive_request():
    started = asyncio.Event()
    cleaned_up = asyncio.Event()

    async def waiting():
        try:
            started.set()
            await asyncio.Future()
        finally:
            cleaned_up.set()

    async def failing():
        await started.wait()
        raise RuntimeError("lane failed")

    with pytest.raises(ExceptionGroup) as exc:
        await _join_lanes(waiting(), failing())
    assert isinstance(exc.value.exceptions[0], RuntimeError)
    assert cleaned_up.is_set()
