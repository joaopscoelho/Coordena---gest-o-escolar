"""conversas, mensagens, comunicados, avisos e push

Revisao: 0002
Revisao anterior: 0001
Criada em: 2026-11-26 19:44:34.078665+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# MySQL 8 com utf8mb4, igual a migracao 0001.
TABELA = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def upgrade() -> None:
    op.create_table(
        "aviso",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "COMUNICADO",
                "MENSAGEM",
                "MENCAO",
                "ALERTA_TURMA",
                "PEDIDO_ACESSO",
                "EVENTO",
                "SISTEMA",
                name="tipoaviso",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("titulo", sa.String(length=160), nullable=False),
        sa.Column("texto", sa.String(length=500), nullable=True),
        sa.Column("link_json", sa.JSON(), nullable=True),
        sa.Column("lido_em", sa.DateTime(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_aviso_lido_em", "aviso", ["lido_em"])
    op.create_index("ix_aviso_usuario_id", "aviso", ["usuario_id"])

    op.create_table(
        "conversa",
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "CANAL",
                "GRUPO",
                "TURMA",
                "INDIVIDUAL",
                name="tipoconversa",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("nome", sa.String(length=120), nullable=True),
        sa.Column("turma_id", sa.Integer(), nullable=True),
        sa.Column("criada_por_id", sa.Integer(), nullable=True),
        sa.Column("arquivada", sa.Boolean(), nullable=False),
        sa.Column("ultima_mensagem_em", sa.DateTime(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["criada_por_id"],
            ["usuario.id"],
        ),
        sa.ForeignKeyConstraint(
            ["escola_id"],
            ["escola.id"],
        ),
        sa.ForeignKeyConstraint(
            ["turma_id"],
            ["turma.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_conversa_escola_id", "conversa", ["escola_id"])
    op.create_index("ix_conversa_tipo", "conversa", ["tipo"])
    op.create_index("ix_conversa_turma_id", "conversa", ["turma_id"])
    op.create_index("ix_conversa_ultima_mensagem_em", "conversa", ["ultima_mensagem_em"])

    op.create_table(
        "preferencia_notificacao",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("silencio_noturno", sa.Boolean(), nullable=False),
        sa.Column("hora_inicio_silencio", sa.Integer(), nullable=False),
        sa.Column("hora_fim_silencio", sa.Integer(), nullable=False),
        sa.Column("silencio_fim_de_semana", sa.Boolean(), nullable=False),
        sa.Column("resumo_diario", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("usuario_id"),
        **TABELA,
    )
    op.create_table(
        "push_inscricao",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("endpoint", sa.String(length=512), nullable=False),
        sa.Column("chaves_json", sa.JSON(), nullable=False),
        sa.Column("agente", sa.String(length=255), nullable=True),
        sa.Column("falhas", sa.Integer(), nullable=False),
        sa.Column("ultima_falha_em", sa.DateTime(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("endpoint"),
        **TABELA,
    )
    op.create_index("ix_push_inscricao_usuario_id", "push_inscricao", ["usuario_id"])

    op.create_table(
        "conversa_membro",
        sa.Column("conversa_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("ultima_leitura_em", sa.DateTime(), nullable=True),
        sa.Column("silenciada", sa.Boolean(), nullable=False),
        sa.Column("fixada", sa.Boolean(), nullable=False),
        sa.Column("entrou_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["conversa_id"], ["conversa.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("conversa_id", "usuario_id"),
        sa.UniqueConstraint("conversa_id", "usuario_id", name="uq_conversa_membro"),
        **TABELA,
    )
    op.create_table(
        "mensagem",
        sa.Column("conversa_id", sa.Integer(), nullable=False),
        sa.Column("autor_id", sa.Integer(), nullable=True),
        sa.Column(
            "tipo",
            sa.Enum(
                "TEXTO",
                "ANEXO",
                "ARQUIVO_DRIVE",
                "REGISTRO",
                "ALERTA",
                "SISTEMA",
                "COMUNICADO",
                name="tipomensagem",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("conteudo_json", sa.JSON(), nullable=False),
        sa.Column("criada_em", sa.DateTime(), nullable=False),
        sa.Column("editada_em", sa.DateTime(), nullable=True),
        sa.Column("removida_em", sa.DateTime(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.ForeignKeyConstraint(
            ["autor_id"],
            ["usuario.id"],
        ),
        sa.ForeignKeyConstraint(["conversa_id"], ["conversa.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_mensagem_autor_id", "mensagem", ["autor_id"])
    op.create_index("ix_mensagem_conversa_id", "mensagem", ["conversa_id"])
    op.create_index("ix_mensagem_criada_em", "mensagem", ["criada_em"])

    op.create_table(
        "anexo",
        sa.Column("mensagem_id", sa.Integer(), nullable=True),
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column("enviado_por_id", sa.Integer(), nullable=True),
        sa.Column("nome", sa.String(length=255), nullable=False),
        sa.Column("tamanho", sa.Integer(), nullable=False),
        sa.Column("tipo_mime", sa.String(length=120), nullable=False),
        sa.Column("caminho_storage", sa.String(length=512), nullable=False),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["enviado_por_id"],
            ["usuario.id"],
        ),
        sa.ForeignKeyConstraint(
            ["escola_id"],
            ["escola.id"],
        ),
        sa.ForeignKeyConstraint(["mensagem_id"], ["mensagem.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_anexo_escola_id", "anexo", ["escola_id"])
    op.create_index("ix_anexo_mensagem_id", "anexo", ["mensagem_id"])

    op.create_table(
        "comunicado",
        sa.Column("mensagem_id", sa.Integer(), nullable=False),
        sa.Column("titulo", sa.String(length=160), nullable=False),
        sa.Column("prazo", sa.Date(), nullable=True),
        sa.Column("pede_confirmacao", sa.Boolean(), nullable=False),
        sa.Column("urgente", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["mensagem_id"], ["mensagem.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("mensagem_id"),
        **TABELA,
    )
    op.create_table(
        "comunicado_leitura",
        sa.Column("mensagem_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("confirmado_em", sa.DateTime(), nullable=True),
        sa.Column("lembrado_em", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["mensagem_id"], ["mensagem.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("mensagem_id", "usuario_id"),
        **TABELA,
    )
    op.create_table(
        "mensagem_status",
        sa.Column("mensagem_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("entregue_em", sa.DateTime(), nullable=True),
        sa.Column("lida_em", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["mensagem_id"], ["mensagem.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuario.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("mensagem_id", "usuario_id"),
        **TABELA,
    )


def downgrade() -> None:
    op.drop_table("mensagem_status")
    op.drop_table("comunicado_leitura")
    op.drop_table("comunicado")
    op.drop_index("ix_anexo_mensagem_id", table_name="anexo")
    op.drop_index("ix_anexo_escola_id", table_name="anexo")

    op.drop_table("anexo")
    op.drop_index("ix_mensagem_criada_em", table_name="mensagem")
    op.drop_index("ix_mensagem_conversa_id", table_name="mensagem")
    op.drop_index("ix_mensagem_autor_id", table_name="mensagem")

    op.drop_table("mensagem")
    op.drop_table("conversa_membro")
    op.drop_index("ix_push_inscricao_usuario_id", table_name="push_inscricao")

    op.drop_table("push_inscricao")
    op.drop_table("preferencia_notificacao")
    op.drop_index("ix_conversa_ultima_mensagem_em", table_name="conversa")
    op.drop_index("ix_conversa_turma_id", table_name="conversa")
    op.drop_index("ix_conversa_tipo", table_name="conversa")
    op.drop_index("ix_conversa_escola_id", table_name="conversa")

    op.drop_table("conversa")
    op.drop_index("ix_aviso_usuario_id", table_name="aviso")
    op.drop_index("ix_aviso_lido_em", table_name="aviso")

    op.drop_table("aviso")
