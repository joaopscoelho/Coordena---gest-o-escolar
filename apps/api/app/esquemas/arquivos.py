"""Esquemas da aba Arquivos."""

from datetime import datetime

from pydantic import Field

from app.esquemas.comuns import Esquema, PessoaDaEquipe
from app.modelos.arquivo import PapelNoArquivo, TipoDeArquivo


class EstadoDoDrive(Esquema):
    """Se a sincronização com o Google Drive está ligada nesta escola."""

    conectado: bool
    conta: str | None = None
    explicacao: str


class ItemDaPasta(Esquema):
    id: int
    nome: str
    tipo: TipoDeArquivo
    #: Nulo quando a pessoa não alcança o arquivo, só a pasta que o contém.
    papel: PapelNoArquivo | None = None
    #: Numa pasta, quantos itens a pessoa enxerga lá dentro.
    itens: int | None = None
    atualizado_por: str | None = None
    atualizado_em: datetime | None = None
    #: Já existe um pedido de acesso desta pessoa, ainda sem resposta.
    pedido_pendente: bool = False


class Migalha(Esquema):
    id: int
    nome: str


class AcessoDePessoa(Esquema):
    pessoa: PessoaDaEquipe
    papel: PapelNoArquivo | None = None
    #: Alcança só parte do que está dentro da pasta.
    parcial: bool = False


class ConteudoDaPasta(Esquema):
    pasta: Migalha
    caminho: list[Migalha]
    papel: PapelNoArquivo | None = None
    itens: list[ItemDaPasta]
    #: Quem tem acesso a esta pasta, para a direção e quem a administra.
    acessos: list[AcessoDePessoa] = []
    #: Quem pode liberar acesso aqui.
    administradores: list[PessoaDaEquipe] = []


class PedidoDeAcessoResumo(Esquema):
    id: int
    arquivo_id: int
    arquivo_nome: str
    caminho: str
    solicitante: PessoaDaEquipe
    criado_em: datetime
    atendido_em: datetime | None = None


class PedirAcesso(Esquema):
    motivo: str | None = Field(default=None, max_length=300)
