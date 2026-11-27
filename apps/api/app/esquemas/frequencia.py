"""Esquemas da frequência (fase 2)."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.esquemas.comuns import AlunoResumo, Esquema, TurmaResumo
from app.esquemas.conversas import PessoaResumo
from app.modelos.frequencia import (
    ResultadoBuscaAtiva,
    Severidade,
    SituacaoBuscaAtiva,
    SituacaoImportacao,
    TipoAlerta,
    TipoImportacao,
    TipoRegistro,
)


class ColunaDaPlanilha(BaseModel):
    chave: str
    rotulo: str
    obrigatorio_no_completo: bool
    obrigatorio_na_busca_ativa: bool


class ErroDeLinha(BaseModel):
    numero: int
    aba: str
    coluna: str | None = None
    mensagem: str


class AlertaQueMuda(BaseModel):
    aluno: str
    tipo: str


class PreviaDaImportacao(BaseModel):
    importacao_id: int
    tipo: TipoImportacao
    arquivo_nome: str
    abas: list[str]
    cabecalho: list[str]
    mapa: dict[str, str]
    campos: list[ColunaDaPlanilha]
    linhas_validas: int
    erros: list[ErroDeLinha]
    alunos_novos: list[str]
    alunos_conhecidos: int
    turmas_novas: list[str]
    alertas_que_surgem: list[AlertaQueMuda]
    alertas_que_somem: list[AlertaQueMuda]
    faixas: dict[str, int]
    dias_letivos_estimados: int | None = None
    aviso_de_dias_letivos: str | None = None
    exemplo: list[dict[str, Any]] = Field(default_factory=list)


class AplicarImportacao(BaseModel):
    mapa: dict[str, str] | None = None


class ImportacaoNaLista(Esquema):
    id: int
    tipo: TipoImportacao
    situacao: SituacaoImportacao
    arquivo_nome: str
    linhas: int
    linhas_com_erro: int
    criado_em: datetime
    aplicada_em: datetime | None = None
    desfeita_em: datetime | None = None
    resumo_json: dict[str, Any] | None = None
    criado_por: PessoaResumo | None = None


class AlertaDoAluno(BaseModel):
    tipo: str
    severidade: str
    explicacao: str
    detalhe: str | None = None
    aberto_em: datetime


class RetratoDeFrequencia(Esquema):
    dias_letivos: int | None = None
    faltas: int | None = None
    faltas_justificadas_importadas: int | None = None
    dias_mes: int | None = None
    faltas_mes: int | None = None
    faltas_seguidas: int | None = None
    media: float | None = None
    percentual_presenca: float | None = None


class AlertaResumo(Esquema):
    tipo: TipoAlerta
    severidade: Severidade
    aberto_em: datetime


class BuscaAtivaResumo(Esquema):
    id: int
    situacao: SituacaoBuscaAtiva
    aberta_em: datetime
    motivo: str | None = None
    resultado: ResultadoBuscaAtiva | None = None
    encerrada_em: datetime | None = None
    aluno: AlunoResumo | None = None


class AlunoNaFrequencia(BaseModel):
    aluno: AlunoResumo
    retrato: RetratoDeFrequencia | None = None
    alertas: list[AlertaResumo] = []
    busca_ativa: BuscaAtivaResumo | None = None
    faixa: str


class SituacaoDaTurma(BaseModel):
    turma_id: int
    nome: str
    alunos: int
    faixas: dict[str, int]


class UltimaImportacao(BaseModel):
    id: int
    arquivo: str
    tipo: str
    aplicada_em: datetime | None = None
    por: str | None = None


class ResumoDaFrequencia(BaseModel):
    total_de_alunos: int
    com_dados: int
    frequencia_media: float | None = None
    abaixo_de_75: int
    conselho_tutelar: int
    busca_ativa: int
    pe_de_meia_em_risco: int
    alerta_de_media: int
    faltas_justificadas: int
    turmas: list[SituacaoDaTurma]
    ultima_importacao: UltimaImportacao | None = None


class RegistroDoAluno(Esquema):
    id: int
    tipo: TipoRegistro
    texto: str
    criado_em: datetime
    autor: PessoaResumo | None = None


class PontoDaEvolucao(BaseModel):
    importacao_id: int
    percentual: float | None = None
    faltas: int | None = None
    dias_letivos: int | None = None


class FichaDoAluno(BaseModel):
    aluno: AlunoResumo
    turma: TurmaResumo | None = None
    retrato: RetratoDeFrequencia | None = None
    alertas: list[AlertaDoAluno]
    evolucao: list[PontoDaEvolucao]
    historico: list[RegistroDoAluno]
    busca_ativa: BuscaAtivaResumo | None = None
    limite_conselho_tutelar: float | None = None


class AbrirBuscaAtiva(BaseModel):
    aluno_id: int
    motivo: str | None = Field(default=None, max_length=300)


class RegistrarContato(BaseModel):
    texto: str = Field(min_length=3, max_length=2000)


class EncerrarBuscaAtiva(BaseModel):
    resultado: ResultadoBuscaAtiva
    observacao: str | None = Field(default=None, max_length=2000)


class LinhaDoConselhoTutelar(BaseModel):
    matricula: str
    nome: str
    turma: str
    dias_letivos: int | None = None
    faltas: int | None = None
    faltas_justificadas: int | None = None
    percentual_presenca: float | None = None
    limite: float | None = None


class RelacaoDoConselhoTutelar(BaseModel):
    geradaem: datetime
    escola: str
    total: int
    linhas: list[LinhaDoConselhoTutelar]
    texto: str


class NovoRegistro(BaseModel):
    tipo: TipoRegistro = TipoRegistro.OBSERVACAO
    texto: str = Field(min_length=3, max_length=2000)
    publicar_no_grupo: bool = False


class DatasDaImportacao(BaseModel):
    periodo_inicio: date | None = None
    periodo_fim: date | None = None
