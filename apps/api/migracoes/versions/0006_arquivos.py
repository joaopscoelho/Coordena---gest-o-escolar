"""arquivos da escola, permissoes e pedidos de acesso

Revisao: 0006
Revisao anterior: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIPO_DE_ARQUIVO = sa.Enum(
    "pasta",
    "documento",
    "planilha",
    "pdf",
    "apresentacao",
    "outro",
    name="tipodearquivo",
    native_enum=False,
    length=20,
)
ALVO = sa.Enum(
    "pessoa", "equipe", "perfil", "turma", name="alvodapermissao", native_enum=False, length=20
)
PAPEL = sa.Enum("leitor", "editor", name="papelnoarquivo", native_enum=False, length=20)


def upgrade() -> None:
    op.create_table(
        "arquivo",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column("pasta_id", sa.Integer(), nullable=True),
        sa.Column("nome", sa.String(length=255), nullable=False),
        sa.Column("tipo", TIPO_DE_ARQUIVO, nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("herda_permissao", sa.Boolean(), nullable=False),
        sa.Column("atualizado_por_id", sa.Integer(), nullable=True),
        sa.Column("atualizado_em", sa.DateTime(), nullable=True),
        sa.Column("id_no_drive", sa.String(length=128), nullable=True),
        sa.ForeignKeyConstraint(["atualizado_por_id"], ["usuario.id"]),
        sa.ForeignKeyConstraint(["escola_id"], ["escola.id"]),
        sa.ForeignKeyConstraint(["pasta_id"], ["arquivo.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_arquivo_escola_id"), "arquivo", ["escola_id"])
    op.create_index(op.f("ix_arquivo_pasta_id"), "arquivo", ["pasta_id"])
    op.create_index(op.f("ix_arquivo_id_no_drive"), "arquivo", ["id_no_drive"])

    op.create_table(
        "permissao_de_arquivo",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("arquivo_id", sa.Integer(), nullable=False),
        sa.Column("alvo", ALVO, nullable=False),
        sa.Column("papel", PAPEL, nullable=False),
        sa.Column("pessoa_id", sa.Integer(), nullable=True),
        sa.Column("perfil", sa.String(length=20), nullable=True),
        sa.Column("turma_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["arquivo_id"], ["arquivo.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pessoa_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["turma_id"], ["turma.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_permissao_de_arquivo_arquivo_id"), "permissao_de_arquivo", ["arquivo_id"]
    )

    op.create_table(
        "pedido_de_acesso",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("arquivo_id", sa.Integer(), nullable=False),
        sa.Column("solicitante_id", sa.Integer(), nullable=False),
        sa.Column("atendido_em", sa.DateTime(), nullable=True),
        sa.Column("atendido_por_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["arquivo_id"], ["arquivo.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["atendido_por_id"], ["usuario.id"]),
        sa.ForeignKeyConstraint(["solicitante_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pedido_de_acesso_arquivo_id"), "pedido_de_acesso", ["arquivo_id"])
    op.create_index(
        op.f("ix_pedido_de_acesso_solicitante_id"), "pedido_de_acesso", ["solicitante_id"]
    )


def downgrade() -> None:
    op.drop_table("pedido_de_acesso")
    op.drop_table("permissao_de_arquivo")
    op.drop_table("arquivo")
