"""Esquemas do calendário letivo e das faltas justificadas (fase 3)."""

from datetime import date, datetime, time

from pydantic import BaseModel, Field

from app.esquemas.comuns import Esquema
from app.modelos.calendario import (
    MotivoLegal,
    PublicoDoEvento,
    TipoDeDia,
    TipoDeEvento,
)


class PeriodoDoAno(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    inicio: date
    fim: date


class PeriodoNoResumo(PeriodoDoAno):
    id: int
    dias_letivos: int


class DiaNoResumo(BaseModel):
    id: int
    inicio: date
    fim: date
    nome: str
    tipo: str
    conta_como_letivo: bool


class CriarCalendario(BaseModel):
    ano: int = Field(ge=2000, le=2100)
    inicio: date
    fim: date
    periodos: list[PeriodoDoAno] = []


class MarcarDia(BaseModel):
    inicio: date
    fim: date | None = None
    nome: str = Field(min_length=1, max_length=120)
    tipo: TipoDeDia


class ResumoDoCalendario(BaseModel):
    ano: int
    inicio: date
    fim: date
    dias_letivos: int
    ate_hoje: int
    restantes: int
    fecha_o_minimo: bool
    faltam_para_o_minimo: int
    periodos: list[PeriodoNoResumo]
    dias: list[DiaNoResumo]


class CriarEvento(BaseModel):
    titulo: str = Field(min_length=2, max_length=160)
    tipo: TipoDeEvento = TipoDeEvento.OUTRO
    inicio: date
    fim: date | None = None
    hora: time | None = None
    descricao: str | None = Field(default=None, max_length=2000)
    publico: PublicoDoEvento = PublicoDoEvento.EQUIPE
    avisar_no_canal: bool = False


class EventoResumo(Esquema):
    id: int
    titulo: str
    tipo: TipoDeEvento
    inicio: date
    fim: date
    hora: time | None = None
    descricao: str | None = None
    publico: PublicoDoEvento


class ConferirJustificativa(BaseModel):
    aluno_id: int
    inicio: date
    fim: date


class AvisoDaJustificativa(BaseModel):
    texto: str
    grave: bool = False


class ConferenciaDaJustificativa(BaseModel):
    dias_letivos: int
    avisos: list[AvisoDaJustificativa]


class RegistrarJustificativa(BaseModel):
    inicio: date
    fim: date
    motivo: MotivoLegal
    detalhe: str | None = Field(default=None, max_length=500)
    observacao: str | None = Field(default=None, max_length=2000)
    documento_anexo_id: int | None = None


class JustificativaNaFicha(BaseModel):
    """O que cada perfil enxerga. Motivo e documento só para quem pode (RF21)."""

    id: int
    inicio: date
    fim: date
    dias_letivos: int
    sai_da_conta: bool
    criado_em: datetime
    criado_por: str | None = None
    exige_atividades: bool = False
    motivo: str | None = None
    motivo_em_palavras: str | None = None
    base_legal: str | None = None
    detalhe: str | None = None
    observacao: str | None = None
    documento_anexo_id: int | None = None


class JustificativaRegistrada(BaseModel):
    justificativa: JustificativaNaFicha
    avisos: list[AvisoDaJustificativa]
