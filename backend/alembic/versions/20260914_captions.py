"""keyframe captions (folded into the frozen 0001 baseline)

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-14

Kept as an empty step so databases already stamped at this revision upgrade cleanly.
"""

from typing import Sequence, Union

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
