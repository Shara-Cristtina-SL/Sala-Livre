"""add room capacity constraint

Revision ID: 1f8a85bcc81a
Revises: b35f6e0bdf34
Create Date: 2026-12-06 22:53:28.918104

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1f8a85bcc81a'
down_revision: Union[str, Sequence[str], None] = 'b35f6e0bdf34'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "check_room_capacity_positive",
        "rooms",
        "capacity > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_room_capacity_positive",
        "rooms",
        type_="check",
    )