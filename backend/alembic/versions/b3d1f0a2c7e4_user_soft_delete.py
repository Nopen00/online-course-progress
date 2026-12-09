"""users.deleted_at (T03 soft delete)

Revision ID: b3d1f0a2c7e4
Revises: 82825cd4f422
Create Date: 2026-12-04

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'b3d1f0a2c7e4'
down_revision: Union[str, Sequence[str], None] = '82825cd4f422'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('deleted_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'deleted_at')
