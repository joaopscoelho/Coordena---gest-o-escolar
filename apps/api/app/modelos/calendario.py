"""Calendário letivo e faltas justificadas (fase 3)."""

from datetime import date, datetime, time
from enum import StrEnum

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ChavePrimaria, Criacao


class TipoDeDia(StrEnum):
    FERIADO = "feriado"
    RECESSO = "recesso"
    SEM_AULA = "sem_aula"
    PONTO_FACULTATIVO = "ponto_facultativo"
    #: Sábado que conta como dia letivo; soma em vez de subtrair.
    SABADO_LETIVO = "sabado_letivo"


class TipoDeEvento(StrEnum):
    REUNIAO = "reuniao"
    PRAZO = "prazo"
    AVALIACAO = "avaliacao"
    CONSELHO_DE_CLASSE = "conselho_de_classe"
    EVENTO_DA_ESCOLA = "evento_da_escola"
    OUTRO = "outro"


class PublicoDoEvento(StrEnum):
    EQUIPE = "equipe"
    PROFESSORES = "professores"
    DIRECAO = "direcao"
    ESCOLA = "escola"


class MotivoLegal(StrEnum):
    """RN07 - hipóteses em que a ausência sai da conta de frequência.

    ATESTADO não está aqui de propósito: pela RN06 o atestado justifica a falta,
    mas a falta continua contando. É a distinção que mais confunde na escola.
    """

    EXERCICIOS_DOMICILIARES = "exercicios_domiciliares"
    GESTANTE = "gestante"
    GUARDA_RELIGIOSA = "guarda_religiosa"
    SERVICO_MILITAR = "servico_militar"
    ATESTADO = "atestado"
    OBITO_NA_FAMILIA = "obito_na_familia"
    OUTRO = "outro"


#: Quais motivos tiram a falta da conta (RN07) e qual a base legal de cada um.
SAI_DA_CONTA: dict[MotivoLegal, str] = {
    MotivoLegal.EXERCICIOS_DOMICILIARES: "Decreto-Lei 1.044/1969",
    MotivoLegal.GESTANTE: "Lei 6.202/1975",
    MotivoLegal.GUARDA_RELIGIOSA: "LDB, art. 7-A (Lei 13.796/2019)",
    MotivoLegal.SERVICO_MILITAR: "Decreto-Lei 715/1969",
}


class Calendario(Base, ChavePrimaria, Criacao):
    __tablename__ = "calendario"
    __table_args__ = (UniqueConstraint("escola_id", "ano", name="uq_calendario_escola_ano"),)

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    inicio: Mapped[date] = mapped_column(Date, nullable=False)
    fim: Mapped[date] = mapped_column(Date, nullable=False)

    periodos: Mapped[list["Periodo"]] = relationship(
        back_populates="calendario", cascade="all, delete-orphan", lazy="selectin"
    )
    dias: Mapped[list["DiaDoCalendario"]] = relationship(
        back_populates="calendario", cascade="all, delete-orphan", lazy="selectin"
    )
    eventos: Mapped[list["Evento"]] = relationship(
        back_populates="calendario", cascade="all, delete-orphan"
    )


class Periodo(Base, ChavePrimaria):
    """Trimestre, bimestre ou semestre, conforme o modelo da escola."""

    __tablename__ = "periodo"

    calendario_id: Mapped[int] = mapped_column(
        ForeignKey("calendario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nome: Mapped[str] = mapped_column(String(60), nullable=False)
    inicio: Mapped[date] = mapped_column(Date, nullable=False)
    fim: Mapped[date] = mapped_column(Date, nullable=False)

    calendario: Mapped["Calendario"] = relationship(back_populates="periodos")


class DiaDoCalendario(Base, ChavePrimaria):
    """Feriado, recesso, dia sem aula — e também sábado letivo.

    O escopo chamava esta tabela de `dia_nao_letivo`; ela guarda também os dias
    que **somam** (sábado letivo), por isso o nome mudou (ver docs/decisoes.md, D22).
    """

    __tablename__ = "dia_do_calendario"

    calendario_id: Mapped[int] = mapped_column(
        ForeignKey("calendario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inicio: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    fim: Mapped[date] = mapped_column(Date, nullable=False)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    tipo: Mapped[TipoDeDia] = mapped_column(
        Enum(TipoDeDia, native_enum=False, length=20, validate_strings=True), nullable=False
    )

    calendario: Mapped["Calendario"] = relationship(back_populates="dias")

    @property
    def conta_como_letivo(self) -> bool:
        return self.tipo == TipoDeDia.SABADO_LETIVO


class Evento(Base, ChavePrimaria, Criacao):
    __tablename__ = "evento"

    calendario_id: Mapped[int] = mapped_column(
        ForeignKey("calendario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inicio: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    fim: Mapped[date] = mapped_column(Date, nullable=False)
    hora: Mapped[time | None] = mapped_column(Time)
    titulo: Mapped[str] = mapped_column(String(160), nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text)
    tipo: Mapped[TipoDeEvento] = mapped_column(
        Enum(TipoDeEvento, native_enum=False, length=25, validate_strings=True), nullable=False
    )
    publico: Mapped[PublicoDoEvento] = mapped_column(
        Enum(PublicoDoEvento, native_enum=False, length=20, validate_strings=True),
        default=PublicoDoEvento.EQUIPE,
        nullable=False,
    )
    #: RF26 - marca que o aviso dos próximos dias já foi mandado, para não repetir.
    avisado_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))

    calendario: Mapped["Calendario"] = relationship(back_populates="eventos")
    criado_por: Mapped["Usuario | None"] = relationship(lazy="joined")  # noqa: F821


class FaltaJustificada(Base, ChavePrimaria, Criacao):
    """RF19 a RF22.

    `motivo` e `documento` são dado de saúde: só direção, especialista e
    secretaria enxergam (RF21). O professor vê que há justificativa e o período.
    """

    __tablename__ = "falta_justificada"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("aluno.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inicio: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    fim: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    dias_letivos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    motivo: Mapped[MotivoLegal] = mapped_column(
        Enum(MotivoLegal, native_enum=False, length=30, validate_strings=True), nullable=False
    )
    detalhe: Mapped[str | None] = mapped_column(Text)
    observacao: Mapped[str | None] = mapped_column(Text)
    documento_anexo_id: Mapped[int | None] = mapped_column(ForeignKey("anexo.id"))
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))

    aluno: Mapped["Aluno"] = relationship(lazy="joined")  # noqa: F821
    criado_por: Mapped["Usuario | None"] = relationship(lazy="joined")  # noqa: F821

    @property
    def sai_da_conta(self) -> bool:
        """RN07 - se a ausência deixa de contar na frequência."""
        return self.motivo in SAI_DA_CONTA

    @property
    def base_legal(self) -> str | None:
        return SAI_DA_CONTA.get(self.motivo)
