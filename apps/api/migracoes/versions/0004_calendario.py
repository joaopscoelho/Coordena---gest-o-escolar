"""calendario letivo e faltas justificadas

Revisao: 0004
Revisao anterior: 0003
Criada em: 2026-11-27 14:46:29.279221+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# MySQL 8 com utf8mb4, igual as migracoes anteriores.
TABELA = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def upgrade() -> None:
    op.create_table('calendario',
    sa.Column('escola_id', sa.Integer(), nullable=False),
    sa.Column('ano', sa.Integer(), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('fim', sa.Date(), nullable=False),
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['escola_id'], ['escola.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('escola_id', 'ano', name='uq_calendario_escola_ano'),
        **TABELA,
    )
    op.create_index("ix_calendario_ano", "calendario", ["ano"])
    op.create_index("ix_calendario_escola_id", "calendario", ["escola_id"])

    op.create_table('dia_do_calendario',
    sa.Column('calendario_id', sa.Integer(), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('fim', sa.Date(), nullable=False),
    sa.Column('nome', sa.String(length=120), nullable=False),
    sa.Column('tipo', sa.Enum('FERIADO', 'RECESSO', 'SEM_AULA', 'PONTO_FACULTATIVO', 'SABADO_LETIVO', name='tipodedia', native_enum=False, length=20), nullable=False),
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.ForeignKeyConstraint(['calendario_id'], ['calendario.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
        **TABELA,
    )
    op.create_index("ix_dia_do_calendario_calendario_id", "dia_do_calendario", ["calendario_id"])
    op.create_index("ix_dia_do_calendario_inicio", "dia_do_calendario", ["inicio"])

    op.create_table('evento',
    sa.Column('calendario_id', sa.Integer(), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('fim', sa.Date(), nullable=False),
    sa.Column('hora', sa.Time(), nullable=True),
    sa.Column('titulo', sa.String(length=160), nullable=False),
    sa.Column('descricao', sa.Text(), nullable=True),
    sa.Column('tipo', sa.Enum('REUNIAO', 'PRAZO', 'AVALIACAO', 'CONSELHO_DE_CLASSE', 'EVENTO_DA_ESCOLA', 'OUTRO', name='tipodeevento', native_enum=False, length=25), nullable=False),
    sa.Column('publico', sa.Enum('EQUIPE', 'PROFESSORES', 'DIRECAO', 'ESCOLA', name='publicodoevento', native_enum=False, length=20), nullable=False),
    sa.Column('avisado_em', sa.DateTime(), nullable=True),
    sa.Column('criado_por_id', sa.Integer(), nullable=True),
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['calendario_id'], ['calendario.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['criado_por_id'], ['usuario.id'], ),
    sa.PrimaryKeyConstraint('id'),
        **TABELA,
    )
    op.create_index("ix_evento_calendario_id", "evento", ["calendario_id"])
    op.create_index("ix_evento_inicio", "evento", ["inicio"])

    op.create_table('periodo',
    sa.Column('calendario_id', sa.Integer(), nullable=False),
    sa.Column('nome', sa.String(length=60), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('fim', sa.Date(), nullable=False),
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.ForeignKeyConstraint(['calendario_id'], ['calendario.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
        **TABELA,
    )
    op.create_index("ix_periodo_calendario_id", "periodo", ["calendario_id"])

    op.create_table('falta_justificada',
    sa.Column('aluno_id', sa.Integer(), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('fim', sa.Date(), nullable=False),
    sa.Column('dias_letivos', sa.Integer(), nullable=False),
    sa.Column('motivo', sa.Enum('EXERCICIOS_DOMICILIARES', 'GESTANTE', 'GUARDA_RELIGIOSA', 'SERVICO_MILITAR', 'ATESTADO', 'OBITO_NA_FAMILIA', 'OUTRO', name='motivolegal', native_enum=False, length=30), nullable=False),
    sa.Column('detalhe', sa.Text(), nullable=True),
    sa.Column('observacao', sa.Text(), nullable=True),
    sa.Column('documento_anexo_id', sa.Integer(), nullable=True),
    sa.Column('criado_por_id', sa.Integer(), nullable=True),
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['aluno_id'], ['aluno.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['criado_por_id'], ['usuario.id'], ),
    sa.ForeignKeyConstraint(['documento_anexo_id'], ['anexo.id'], ),
    sa.PrimaryKeyConstraint('id'),
        **TABELA,
    )
    op.create_index("ix_falta_justificada_aluno_id", "falta_justificada", ["aluno_id"])
    op.create_index("ix_falta_justificada_fim", "falta_justificada", ["fim"])
    op.create_index("ix_falta_justificada_inicio", "falta_justificada", ["inicio"])



def downgrade() -> None:
    op.drop_index("ix_falta_justificada_inicio", table_name="falta_justificada")
    op.drop_index("ix_falta_justificada_fim", table_name="falta_justificada")
    op.drop_index("ix_falta_justificada_aluno_id", table_name="falta_justificada")

    op.drop_table('falta_justificada')
    op.drop_index("ix_periodo_calendario_id", table_name="periodo")

    op.drop_table('periodo')
    op.drop_index("ix_evento_inicio", table_name="evento")
    op.drop_index("ix_evento_calendario_id", table_name="evento")

    op.drop_table('evento')
    op.drop_index("ix_dia_do_calendario_inicio", table_name="dia_do_calendario")
    op.drop_index("ix_dia_do_calendario_calendario_id", table_name="dia_do_calendario")

    op.drop_table('dia_do_calendario')
    op.drop_index("ix_calendario_escola_id", table_name="calendario")
    op.drop_index("ix_calendario_ano", table_name="calendario")

    op.drop_table('calendario')
