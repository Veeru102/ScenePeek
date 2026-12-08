"""benchmark datasets, experiments, model version registry, priority bands (folded into the frozen 0001 baseline)

Revision ID: 0004
Revises: 0003
Create Date: 2026-09-15

Kept as an empty step so databases already stamped at this revision upgrade cleanly.
"""

from typing import Sequence, Union

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
