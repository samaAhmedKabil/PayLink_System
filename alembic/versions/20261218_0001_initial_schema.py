"""create initial PayLink schema

Revision ID: 20261218_0001
Revises:
Create Date: 2026-12-18
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261218_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    from app.infrastructure.database.models import Base
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    from app.infrastructure.database.models import Base
    Base.metadata.drop_all(bind=bind)
