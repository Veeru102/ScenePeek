"""hard-negative training examples (folded into the frozen 0001 baseline)

Revision ID: 0006
Revises: 0005
Create Date: 2026-09-17

Kept as an empty step so databases already stamped at this revision upgrade cleanly.
"""

from typing import Sequence, Union

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
