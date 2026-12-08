"""Job handler registry. Handlers are plain functions: handler(ctx, payload)."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from scenepeek.jobs import queue as q


@dataclass
class JobContext:
    engine: Engine
    job: dict[str, Any]
    worker_id: str
    log: Any
    extra: dict[str, Any] = field(default_factory=dict)
    lease_lost: threading.Event = field(default_factory=threading.Event)  # set by the heartbeat

    def session(self) -> Session:
        return Session(self.engine, expire_on_commit=False)

    def fence(self, s: Session | Connection) -> None:
        """First statement of every transaction that writes this job's results (see queue.fence)."""
        q.fence(s.connection() if isinstance(s, Session) else s, self.job)

    def check_lease(self) -> None:
        """Cheap early exit between expensive stages once the heartbeat has noticed the loss."""
        if self.lease_lost.is_set():
            raise q.LeaseLost(f"job {self.job['id']} lease lost")


Handler = Callable[[JobContext, dict[str, Any]], None]


@dataclass
class JobSpec:
    type: str
    queue: str
    handler: Handler


_REGISTRY: dict[str, JobSpec] = {}


def job(type: str, *, queue: str = "cpu"):
    def deco(fn: Handler) -> Handler:
        _REGISTRY[type] = JobSpec(type=type, queue=queue, handler=fn)
        return fn

    return deco


def get_spec(type: str) -> JobSpec:
    try:
        return _REGISTRY[type]
    except KeyError:
        raise KeyError(f"no handler registered for job type {type!r}") from None


def queue_for(type: str) -> str:
    return _REGISTRY[type].queue


def load_handlers() -> None:
    """Import pipeline modules so their @job decorators register."""
    import scenepeek.pipeline.handlers  # noqa: F401
