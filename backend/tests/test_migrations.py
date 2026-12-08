"""Migrations are the schema's source of truth: an empty database upgraded to head must match the
SQLAlchemy models exactly (what `alembic check` enforces), and downgrade/upgrade must round-trip."""

from pathlib import Path

import psycopg
import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

import scenepeek.models  # noqa: F401
from alembic import command
from scenepeek.core.db import Base
from tests.conftest import ADMIN_URL

DB = "scenepeek_migtest"
URL = "postgresql+psycopg://" + ADMIN_URL.rsplit("/", 1)[0].split("://", 1)[1] + f"/{DB}"
INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def empty_db():
    with psycopg.connect(ADMIN_URL, autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {DB}")
    cfg = Config(str(INI))
    cfg.attributes["database_url"] = URL
    yield cfg
    with psycopg.connect(ADMIN_URL, autocommit=True) as c:
        c.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")


def _drift(url: str) -> list:
    eng = create_engine(url)
    try:
        with eng.connect() as conn:
            diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    finally:
        eng.dispose()
    # the temporal lane's partial expression HNSW indexes are created at runtime per model version;
    # the embedding-dimension table comments are provenance written by 0001, not part of the models
    return [
        d
        for d in diff
        if not (d[0] == "remove_index" and d[1].name.startswith("ix_embeddings_hnsw_"))
        and d[0] != "remove_table_comment"
    ]


def test_upgrade_from_empty_matches_models(empty_db):
    command.upgrade(empty_db, "head")
    assert _drift(URL) == []


def test_downgrade_to_base_and_back(empty_db):
    command.upgrade(empty_db, "head")
    command.downgrade(empty_db, "base")
    eng = create_engine(URL)
    assert set(inspect(eng).get_table_names()) <= {"alembic_version"}
    eng.dispose()
    command.upgrade(empty_db, "head")
    assert _drift(URL) == []
