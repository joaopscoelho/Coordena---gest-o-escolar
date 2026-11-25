"""Base da Fase 0: escola, usuario, turma, usuario_turma, aluno, auditoria.

Revisao: 0001
Revisao anterior: nenhuma
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# MySQL 8 com utf8mb4 (escopo, secao 3). As datas sao gravadas em UTC.
TABELA = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

PERFIL = sa.Enum(
    "DIRECAO",
    "ESPECIALISTA",
    "SECRETARIA",
    "PROFESSOR",
    "PENDENTE",
    name="perfil",
    native_enum=False,
    length=20,
)


def upgrade() -> None:
    op.create_table(
        "escola",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nome", sa.String(length=255), nullable=False),
        sa.Column("codigo_inep", sa.String(length=12), nullable=True),
        sa.Column("dominio_google", sa.String(length=120), nullable=True),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )

    op.create_table(
        "turma",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column("codigo_externo", sa.String(length=32), nullable=False),
        sa.Column("serie", sa.String(length=16), nullable=False),
        sa.Column("etapa", sa.String(length=16), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=True),
        sa.Column("nome_exibicao", sa.String(length=80), nullable=False),
        sa.Column("ano_letivo", sa.Integer(), nullable=False),
        sa.Column("ativa", sa.Boolean(), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["escola_id"], ["escola.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("escola_id", "codigo_externo", name="uq_turma_escola_codigo"),
        **TABELA,
    )
    op.create_index("ix_turma_escola_id", "turma", ["escola_id"])
    op.create_index("ix_turma_codigo_externo", "turma", ["codigo_externo"])
    op.create_index("ix_turma_ano_letivo", "turma", ["ano_letivo"])

    op.create_table(
        "usuario",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column("google_sub", sa.String(length=64), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("nome", sa.String(length=255), nullable=False),
        sa.Column("foto_url", sa.String(length=512), nullable=True),
        sa.Column("perfil", PERFIL, nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("sessao_versao", sa.Integer(), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(), nullable=False),
        sa.Column("aprovado_por_id", sa.Integer(), nullable=True),
        sa.Column("aprovado_em", sa.DateTime(), nullable=True),
        sa.Column("ultimo_acesso_em", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["aprovado_por_id"], ["usuario.id"]),
        sa.ForeignKeyConstraint(["escola_id"], ["escola.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("escola_id", "email", name="uq_usuario_escola_email"),
        **TABELA,
    )
    op.create_index("ix_usuario_escola_id", "usuario", ["escola_id"])
    op.create_index("ix_usuario_google_sub", "usuario", ["google_sub"], unique=True)
    op.create_index("ix_usuario_email", "usuario", ["email"])
    op.create_index("ix_usuario_perfil", "usuario", ["perfil"])

    op.create_table(
        "usuario_turma",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("turma_id", sa.Integer(), nullable=False),
        sa.Column("disciplina", sa.String(length=80), nullable=False),
        sa.ForeignKeyConstraint(["turma_id"], ["turma.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("usuario_id", "turma_id", "disciplina"),
        **TABELA,
    )

    op.create_table(
        "aluno",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column("matricula", sa.String(length=32), nullable=False),
        sa.Column("nome", sa.String(length=255), nullable=False),
        sa.Column("turma_id", sa.Integer(), nullable=True),
        sa.Column("participa_pe_de_meia", sa.Boolean(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["escola_id"], ["escola.id"]),
        sa.ForeignKeyConstraint(["turma_id"], ["turma.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("escola_id", "matricula", name="uq_aluno_escola_matricula"),
        **TABELA,
    )
    op.create_index("ix_aluno_escola_id", "aluno", ["escola_id"])
    op.create_index("ix_aluno_matricula", "aluno", ["matricula"])
    op.create_index("ix_aluno_turma_id", "aluno", ["turma_id"])

    op.create_table(
        "auditoria",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("acao", sa.String(length=80), nullable=False),
        sa.Column("entidade", sa.String(length=60), nullable=False),
        sa.Column("entidade_id", sa.String(length=64), nullable=True),
        sa.Column("dados_json", sa.JSON(), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"]),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_auditoria_usuario_id", "auditoria", ["usuario_id"])
    op.create_index("ix_auditoria_acao", "auditoria", ["acao"])
    op.create_index("ix_auditoria_entidade", "auditoria", ["entidade"])


def downgrade() -> None:
    op.drop_table("auditoria")
    op.drop_table("aluno")
    op.drop_table("usuario_turma")
    op.drop_table("usuario")
    op.drop_table("turma")
    op.drop_table("escola")
