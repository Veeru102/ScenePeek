"""priority bands 10^6 apart (chunk offsets can no longer leave their band)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-07

Videos get the new band values exactly. Jobs still queued/running keep their relative order and
their sign (online vs offline) by scaling: old bands were 100 apart, new ones 10^6.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_TO_NEW = {100: 2_000_000, 0: 1_000_000, -100: -1_000_000, -200: -2_000_000}


def upgrade() -> None:
    cases = " ".join(f"WHEN {o} THEN {n}" for o, n in OLD_TO_NEW.items())
    op.execute(f"UPDATE videos SET priority_band = CASE priority_band {cases} ELSE priority_band * 10000 END")
    op.execute("UPDATE jobs SET priority = priority * 10000 WHERE status IN ('queued', 'running')")
    op.execute("ALTER TABLE videos ALTER COLUMN priority_band SET DEFAULT 1000000")


def downgrade() -> None:
    cases = " ".join(f"WHEN {n} THEN {o}" for o, n in OLD_TO_NEW.items())
    op.execute(f"UPDATE videos SET priority_band = CASE priority_band {cases} ELSE priority_band / 10000 END")
    op.execute("UPDATE jobs SET priority = priority / 10000 WHERE status IN ('queued', 'running')")
    op.execute("ALTER TABLE videos ALTER COLUMN priority_band SET DEFAULT 0")
