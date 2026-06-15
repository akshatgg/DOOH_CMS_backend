"""add device_info json column to screens

Stores the full raw device profile the screen reports at registration, so any
field the APK sends is captured without a schema change.

Revision ID: 0002_screen_device_info
Revises: 0001_initial
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_screen_device_info"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("screens", sa.Column("device_info", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("screens", "device_info")
