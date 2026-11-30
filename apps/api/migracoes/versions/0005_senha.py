"""entrada por e-mail e senha

Revisao: 0005
Revisao anterior: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("usuario", sa.Column("senha_hash", sa.String(length=255), nullable=True))
    op.add_column("usuario", sa.Column("senha_definida_em", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("usuario", "senha_definida_em")
    op.drop_column("usuario", "senha_hash")
