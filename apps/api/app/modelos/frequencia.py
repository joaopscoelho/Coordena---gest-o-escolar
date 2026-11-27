"""Tabelas da frequência (fase 2).

O desenho guarda **retratos** (`frequencia_snapshot`) em vez de sobrescrever os
números do aluno: é o que permite desfazer a última importação (RF33) e mostrar a
evolução ao longo do ano.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ChavePrimaria, Criacao


class TipoImportacao(StrEnum):
    #: Relatório com todos os alunos da turma: alimenta médias, gráficos e alertas.
    COMPLETO = "completo"
    #: Lista "BA": só alunos em alerta, período curto. Não mexe nas médias da turma.
    BUSCA_ATIVA = "busca_ativa"


class SituacaoImportacao(StrEnum):
    PREVIA = "previa"
    APLICADA = "aplicada"
    DESFEITA = "desfeita"


class TipoAlerta(StrEnum):
    REPROVACAO_POR_FALTA = "reprovacao_por_falta"
    CONSELHO_TUTELAR = "conselho_tutelar"
    BUSCA_ATIVA = "busca_ativa"
    PE_DE_MEIA = "pe_de_meia"
    MEDIA = "media"


class Severidade(StrEnum):
    ATENCAO = "atencao"
    GRAVE = "grave"


class SituacaoBuscaAtiva(StrEnum):
    ABERTA = "aberta"
    EM_CONTATO = "em_contato"
    ENCERRADA = "encerrada"


class ResultadoBuscaAtiva(StrEnum):
    RETORNOU = "retornou"
    TRANSFERIDO = "transferido"
    SEM_CONTATO = "sem_contato"
    CONSELHO_TUTELAR = "conselho_tutelar"
    OUTRO = "outro"


class TipoRegistro(StrEnum):
    OBSERVACAO = "observacao"
    CONTATO = "contato"
    OCORRENCIA = "ocorrencia"
    BUSCA = "busca"
    JUSTIFICATIVA = "justificativa"


class Importacao(Base, ChavePrimaria, Criacao):
    __tablename__ = "importacao"

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    tipo: Mapped[TipoImportacao] = mapped_column(
        Enum(TipoImportacao, native_enum=False, length=20, validate_strings=True), nullable=False
    )
    situacao: Mapped[SituacaoImportacao] = mapped_column(
        Enum(SituacaoImportacao, native_enum=False, length=20, validate_strings=True),
        default=SituacaoImportacao.PREVIA,
        nullable=False,
        index=True,
    )
    arquivo_nome: Mapped[str] = mapped_column(String(255), nullable=False)
    #: RF34 - o arquivo original não é guardado; fica só a assinatura do cabeçalho.
    assinatura_cabecalho: Mapped[str | None] = mapped_column(String(255))
    data_exportacao: Mapped[date | None] = mapped_column(Date)
    periodo_inicio: Mapped[date | None] = mapped_column(Date)
    periodo_fim: Mapped[date | None] = mapped_column(Date)
    dias_letivos_periodo: Mapped[int | None] = mapped_column(Integer)
    linhas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    linhas_com_erro: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    erros_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    resumo_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    aplicada_em: Mapped[datetime | None] = mapped_column(DateTime)
    desfeita_em: Mapped[datetime | None] = mapped_column(DateTime)

    criado_por: Mapped["Usuario | None"] = relationship(lazy="joined")  # noqa: F821
    retratos: Mapped[list["FrequenciaSnapshot"]] = relationship(
        back_populates="importacao", cascade="all, delete-orphan"
    )


class MapeamentoColunas(Base, ChavePrimaria, Criacao):
    """RF29 - o formato de cada escola é lembrado pela assinatura do cabeçalho."""

    __tablename__ = "mapeamento_colunas"

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    assinatura_cabecalho: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tipo: Mapped[TipoImportacao] = mapped_column(
        Enum(TipoImportacao, native_enum=False, length=20, validate_strings=True), nullable=False
    )
    mapa_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    usado_em: Mapped[datetime | None] = mapped_column(DateTime)
    vezes_usado: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class FrequenciaSnapshot(Base, ChavePrimaria, Criacao):
    """Os números de um aluno no momento de uma importação."""

    __tablename__ = "frequencia_snapshot"

    importacao_id: Mapped[int] = mapped_column(
        ForeignKey("importacao.id", ondelete="CASCADE"), nullable=False, index=True
    )
    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("aluno.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dias_letivos: Mapped[int | None] = mapped_column(Integer)
    faltas: Mapped[int | None] = mapped_column(Integer)
    faltas_justificadas_importadas: Mapped[int | None] = mapped_column(Integer)
    dias_mes: Mapped[int | None] = mapped_column(Integer)
    faltas_mes: Mapped[int | None] = mapped_column(Integer)
    faltas_seguidas: Mapped[int | None] = mapped_column(Integer)
    media: Mapped[float | None] = mapped_column(Float)
    percentual_presenca: Mapped[float | None] = mapped_column(Float)

    importacao: Mapped["Importacao"] = relationship(back_populates="retratos")
    aluno: Mapped["Aluno"] = relationship(lazy="joined")  # noqa: F821


class Alerta(Base, ChavePrimaria):
    """Alerta aberto sobre um aluno. Fecha sozinho quando a situação melhora."""

    __tablename__ = "alerta"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("aluno.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoAlerta] = mapped_column(
        Enum(TipoAlerta, native_enum=False, length=30, validate_strings=True),
        nullable=False,
        index=True,
    )
    severidade: Mapped[Severidade] = mapped_column(
        Enum(Severidade, native_enum=False, length=10, validate_strings=True), nullable=False
    )
    detalhe: Mapped[str | None] = mapped_column(String(300))
    aberto_em: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    importacao_id: Mapped[int | None] = mapped_column(ForeignKey("importacao.id"))

    aluno: Mapped["Aluno"] = relationship(lazy="joined")  # noqa: F821

    @property
    def aberto(self) -> bool:
        return self.resolvido_em is None


class BuscaAtiva(Base, ChavePrimaria):
    """RF16 - acompanhamento de um aluno que parou de vir."""

    __tablename__ = "busca_ativa"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("aluno.id", ondelete="CASCADE"), nullable=False, index=True
    )
    aberta_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    aberta_em: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    motivo: Mapped[str | None] = mapped_column(String(300))
    situacao: Mapped[SituacaoBuscaAtiva] = mapped_column(
        Enum(SituacaoBuscaAtiva, native_enum=False, length=20, validate_strings=True),
        default=SituacaoBuscaAtiva.ABERTA,
        nullable=False,
        index=True,
    )
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime)
    encerrada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    resultado: Mapped[ResultadoBuscaAtiva | None] = mapped_column(
        Enum(ResultadoBuscaAtiva, native_enum=False, length=20, validate_strings=True)
    )
    observacao_final: Mapped[str | None] = mapped_column(Text)

    aluno: Mapped["Aluno"] = relationship(lazy="joined")  # noqa: F821
    aberta_por: Mapped["Usuario | None"] = relationship(  # noqa: F821
        foreign_keys=[aberta_por_id], lazy="joined"
    )


class RegistroAluno(Base, ChavePrimaria, Criacao):
    """Histórico do aluno: observação, contato com a família, ocorrência."""

    __tablename__ = "registro_aluno"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("aluno.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoRegistro] = mapped_column(
        Enum(TipoRegistro, native_enum=False, length=20, validate_strings=True), nullable=False
    )
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    busca_ativa_id: Mapped[int | None] = mapped_column(
        ForeignKey("busca_ativa.id", ondelete="SET NULL"), index=True
    )
    mensagem_id: Mapped[int | None] = mapped_column(ForeignKey("mensagem.id", ondelete="SET NULL"))

    autor: Mapped["Usuario | None"] = relationship(lazy="joined")  # noqa: F821
