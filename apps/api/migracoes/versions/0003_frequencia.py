"""frequencia: importacao, retratos, alertas e busca ativa

Revisao: 0003
Revisao anterior: 0002
Criada em: 2026-11-27 14:15:05.880556+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# MySQL 8 com utf8mb4, igual as migracoes anteriores.
TABELA = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def upgrade() -> None:
    op.create_table(
        "mapeamento_colunas",
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column("assinatura_cabecalho", sa.String(length=255), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("COMPLETO", "BUSCA_ATIVA", name="tipoimportacao", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("mapa_json", sa.JSON(), nullable=False),
        sa.Column("usado_em", sa.DateTime(), nullable=True),
        sa.Column("vezes_usado", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["escola_id"],
            ["escola.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index(
        "ix_mapeamento_colunas_assinatura_cabecalho", "mapeamento_colunas", ["assinatura_cabecalho"]
    )
    op.create_index("ix_mapeamento_colunas_escola_id", "mapeamento_colunas", ["escola_id"])

    op.create_table(
        "importacao",
        sa.Column("escola_id", sa.Integer(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("COMPLETO", "BUSCA_ATIVA", name="tipoimportacao", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column(
            "situacao",
            sa.Enum(
                "PREVIA",
                "APLICADA",
                "DESFEITA",
                name="situacaoimportacao",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("arquivo_nome", sa.String(length=255), nullable=False),
        sa.Column("assinatura_cabecalho", sa.String(length=255), nullable=True),
        sa.Column("data_exportacao", sa.Date(), nullable=True),
        sa.Column("periodo_inicio", sa.Date(), nullable=True),
        sa.Column("periodo_fim", sa.Date(), nullable=True),
        sa.Column("dias_letivos_periodo", sa.Integer(), nullable=True),
        sa.Column("linhas", sa.Integer(), nullable=False),
        sa.Column("linhas_com_erro", sa.Integer(), nullable=False),
        sa.Column("erros_json", sa.JSON(), nullable=True),
        sa.Column("resumo_json", sa.JSON(), nullable=True),
        sa.Column("criado_por_id", sa.Integer(), nullable=True),
        sa.Column("aplicada_em", sa.DateTime(), nullable=True),
        sa.Column("desfeita_em", sa.DateTime(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["criado_por_id"],
            ["usuario.id"],
        ),
        sa.ForeignKeyConstraint(
            ["escola_id"],
            ["escola.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_importacao_escola_id", "importacao", ["escola_id"])
    op.create_index("ix_importacao_situacao", "importacao", ["situacao"])

    op.create_table(
        "alerta",
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "REPROVACAO_POR_FALTA",
                "CONSELHO_TUTELAR",
                "BUSCA_ATIVA",
                "PE_DE_MEIA",
                "MEDIA",
                name="tipoalerta",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column(
            "severidade",
            sa.Enum("ATENCAO", "GRAVE", name="severidade", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column("detalhe", sa.String(length=300), nullable=True),
        sa.Column("aberto_em", sa.DateTime(), nullable=False),
        sa.Column("resolvido_em", sa.DateTime(), nullable=True),
        sa.Column("importacao_id", sa.Integer(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.ForeignKeyConstraint(["aluno_id"], ["aluno.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["importacao_id"],
            ["importacao.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_alerta_aberto_em", "alerta", ["aberto_em"])
    op.create_index("ix_alerta_aluno_id", "alerta", ["aluno_id"])
    op.create_index("ix_alerta_resolvido_em", "alerta", ["resolvido_em"])
    op.create_index("ix_alerta_tipo", "alerta", ["tipo"])

    op.create_table(
        "busca_ativa",
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column("aberta_por_id", sa.Integer(), nullable=True),
        sa.Column("aberta_em", sa.DateTime(), nullable=False),
        sa.Column("motivo", sa.String(length=300), nullable=True),
        sa.Column(
            "situacao",
            sa.Enum(
                "ABERTA",
                "EM_CONTATO",
                "ENCERRADA",
                name="situacaobuscaativa",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("encerrada_em", sa.DateTime(), nullable=True),
        sa.Column("encerrada_por_id", sa.Integer(), nullable=True),
        sa.Column(
            "resultado",
            sa.Enum(
                "RETORNOU",
                "TRANSFERIDO",
                "SEM_CONTATO",
                "CONSELHO_TUTELAR",
                "OUTRO",
                name="resultadobuscaativa",
                native_enum=False,
                length=20,
            ),
            nullable=True,
        ),
        sa.Column("observacao_final", sa.Text(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.ForeignKeyConstraint(
            ["aberta_por_id"],
            ["usuario.id"],
        ),
        sa.ForeignKeyConstraint(["aluno_id"], ["aluno.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["encerrada_por_id"],
            ["usuario.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_busca_ativa_aberta_em", "busca_ativa", ["aberta_em"])
    op.create_index("ix_busca_ativa_aluno_id", "busca_ativa", ["aluno_id"])
    op.create_index("ix_busca_ativa_situacao", "busca_ativa", ["situacao"])

    op.create_table(
        "frequencia_snapshot",
        sa.Column("importacao_id", sa.Integer(), nullable=False),
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column("dias_letivos", sa.Integer(), nullable=True),
        sa.Column("faltas", sa.Integer(), nullable=True),
        sa.Column("faltas_justificadas_importadas", sa.Integer(), nullable=True),
        sa.Column("dias_mes", sa.Integer(), nullable=True),
        sa.Column("faltas_mes", sa.Integer(), nullable=True),
        sa.Column("faltas_seguidas", sa.Integer(), nullable=True),
        sa.Column("media", sa.Float(), nullable=True),
        sa.Column("percentual_presenca", sa.Float(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["aluno_id"], ["aluno.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["importacao_id"], ["importacao.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_frequencia_snapshot_aluno_id", "frequencia_snapshot", ["aluno_id"])
    op.create_index(
        "ix_frequencia_snapshot_importacao_id", "frequencia_snapshot", ["importacao_id"]
    )

    op.create_table(
        "registro_aluno",
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "OBSERVACAO",
                "CONTATO",
                "OCORRENCIA",
                "BUSCA",
                "JUSTIFICATIVA",
                name="tiporegistro",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("autor_id", sa.Integer(), nullable=True),
        sa.Column("busca_ativa_id", sa.Integer(), nullable=True),
        sa.Column("mensagem_id", sa.Integer(), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["aluno_id"], ["aluno.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["autor_id"],
            ["usuario.id"],
        ),
        sa.ForeignKeyConstraint(["busca_ativa_id"], ["busca_ativa.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mensagem_id"], ["mensagem.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        **TABELA,
    )
    op.create_index("ix_registro_aluno_aluno_id", "registro_aluno", ["aluno_id"])
    op.create_index("ix_registro_aluno_busca_ativa_id", "registro_aluno", ["busca_ativa_id"])


def downgrade() -> None:
    op.drop_index("ix_registro_aluno_busca_ativa_id", table_name="registro_aluno")
    op.drop_index("ix_registro_aluno_aluno_id", table_name="registro_aluno")

    op.drop_table("registro_aluno")
    op.drop_index("ix_frequencia_snapshot_importacao_id", table_name="frequencia_snapshot")
    op.drop_index("ix_frequencia_snapshot_aluno_id", table_name="frequencia_snapshot")

    op.drop_table("frequencia_snapshot")
    op.drop_index("ix_busca_ativa_situacao", table_name="busca_ativa")
    op.drop_index("ix_busca_ativa_aluno_id", table_name="busca_ativa")
    op.drop_index("ix_busca_ativa_aberta_em", table_name="busca_ativa")

    op.drop_table("busca_ativa")
    op.drop_index("ix_alerta_tipo", table_name="alerta")
    op.drop_index("ix_alerta_resolvido_em", table_name="alerta")
    op.drop_index("ix_alerta_aluno_id", table_name="alerta")
    op.drop_index("ix_alerta_aberto_em", table_name="alerta")

    op.drop_table("alerta")
    op.drop_index("ix_importacao_situacao", table_name="importacao")
    op.drop_index("ix_importacao_escola_id", table_name="importacao")

    op.drop_table("importacao")
    op.drop_index("ix_mapeamento_colunas_escola_id", table_name="mapeamento_colunas")
    op.drop_index("ix_mapeamento_colunas_assinatura_cabecalho", table_name="mapeamento_colunas")

    op.drop_table("mapeamento_colunas")
