"""versioned embeddings table + chunk.temporal_at (folded into the frozen 0001 baseline)

Revision ID: 0005
Revises: 0004
Create Date: 2026-09-16

Kept as an empty step so databases already stamped at this revision upgrade cleanly.
"""

from typing import Sequence, Union

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
