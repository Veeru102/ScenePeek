"""metric samples (folded into the frozen 0001 baseline)

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-13

Kept as an empty step so databases already stamped at this revision upgrade cleanly.
"""

from typing import Sequence, Union

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
