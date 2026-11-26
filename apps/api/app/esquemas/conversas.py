"""Esquemas das conversas, mensagens, comunicados e avisos (fase 1)."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.esquemas.comuns import Esquema, TurmaResumo
from app.modelos.aviso import TipoAviso
from app.modelos.conversa import TipoConversa
from app.modelos.mensagem import TipoMensagem


class PessoaResumo(Esquema):
    id: int
    nome: str
    email: str
    foto_url: str | None = None


class MembroResumo(Esquema):
    usuario: PessoaResumo
    silenciada: bool = False
    fixada: bool = False


class ComunicadoResumo(Esquema):
    titulo: str
    prazo: date | None = None
    pede_confirmacao: bool = False
    urgente: bool = False


class Mensagem(Esquema):
    id: int
    conversa_id: int
    tipo: TipoMensagem
    conteudo_json: dict[str, Any] = Field(default_factory=dict)
    criada_em: datetime
    editada_em: datetime | None = None
    autor: PessoaResumo | None = None
    comunicado: ComunicadoResumo | None = None
    #: Só vem para o autor da mensagem (RF07).
    entregues: int | None = None
    lidas: int | None = None
    destinatarios: int | None = None


class Conversa(Esquema):
    id: int
    tipo: TipoConversa
    titulo: str
    turma: TurmaResumo | None = None
    nao_lidas: int = 0
    fixada: bool = False
    silenciada: bool = False
    so_direcao_publica: bool = False
    ultima_mensagem_em: datetime | None = None
    resumo_da_ultima: str | None = None


class ConversaDetalhe(Conversa):
    membros: list[PessoaResumo] = []


class CriarConversa(BaseModel):
    tipo: TipoConversa
    nome: str | None = Field(default=None, max_length=120)
    #: Para grupo: quem participa. Para individual: uma pessoa só.
    membros: list[int] = []

    def pedido_de_grupo(self) -> bool:
        return self.tipo == TipoConversa.GRUPO


class AtualizarConversa(BaseModel):
    fixada: bool | None = None
    silenciada: bool | None = None


class EnviarMensagem(BaseModel):
    tipo: TipoMensagem = TipoMensagem.TEXTO
    texto: str | None = Field(default=None, max_length=4000)
    anexo_id: int | None = None
    aluno_id: int | None = None

    def conteudo(self) -> dict[str, Any]:
        return {
            chave: valor
            for chave, valor in {
                "texto": self.texto,
                "anexo_id": self.anexo_id,
                "aluno_id": self.aluno_id,
            }.items()
            if valor is not None
        }


class AnexoCriado(Esquema):
    id: int
    nome: str
    tamanho: int
    tipo_mime: str


class PublicarComunicado(BaseModel):
    titulo: str = Field(min_length=3, max_length=160)
    texto: str = Field(min_length=3, max_length=4000)
    prazo: date | None = None
    pede_confirmacao: bool = False
    urgente: bool = False


class ComunicadoNaLista(BaseModel):
    mensagem_id: int
    titulo: str
    texto: str
    prazo: date | None = None
    pede_confirmacao: bool
    urgente: bool
    publicado_em: datetime
    autor: PessoaResumo | None = None
    confirmado: bool
    confirmacoes: int
    total_de_pessoas: int


class LeituraDeComunicado(BaseModel):
    usuario_id: int
    nome: str
    confirmado_em: datetime | None = None
    lembrado_em: datetime | None = None


class LeiturasDoComunicado(BaseModel):
    mensagem_id: int
    titulo: str
    pede_confirmacao: bool
    prazo: date | None = None
    confirmaram: list[LeituraDeComunicado]
    faltam: list[LeituraDeComunicado]


class Aviso(Esquema):
    id: int
    tipo: TipoAviso
    titulo: str
    texto: str | None = None
    link_json: dict[str, Any] | None = None
    lido_em: datetime | None = None
    criado_em: datetime


class InscricaoPush(BaseModel):
    endpoint: str = Field(min_length=10, max_length=512)
    chaves: dict[str, str]
    agente: str | None = Field(default=None, max_length=255)


class PreferenciaDeNotificacao(Esquema):
    silencio_noturno: bool = True
    hora_inicio_silencio: int = Field(default=19, ge=0, le=23)
    hora_fim_silencio: int = Field(default=7, ge=0, le=23)
    silencio_fim_de_semana: bool = True
    resumo_diario: bool = False


class AtualizarPreferencia(BaseModel):
    silencio_noturno: bool | None = None
    hora_inicio_silencio: int | None = Field(default=None, ge=0, le=23)
    hora_fim_silencio: int | None = Field(default=None, ge=0, le=23)
    silencio_fim_de_semana: bool | None = None
    resumo_diario: bool | None = None
