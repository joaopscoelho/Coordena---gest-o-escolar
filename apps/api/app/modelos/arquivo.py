"""Arquivos da escola (RF08, RF09).

A árvore de pastas espelha o Drive compartilhado da escola. O que cada pessoa
enxerga vem do compartilhamento da própria pasta, que desce para o que está
dentro dela — é o mesmo princípio do Drive, e o motivo de o app nunca decidir
permissão por conta própria: ele lê a permissão e mostra o que ela já permite.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ChavePrimaria, Criacao


class TipoDeArquivo(StrEnum):
    PASTA = "pasta"
    DOCUMENTO = "documento"
    PLANILHA = "planilha"
    PDF = "pdf"
    APRESENTACAO = "apresentacao"
    OUTRO = "outro"


class PapelNoArquivo(StrEnum):
    """Os dois papéis do Drive que interessam ao app."""

    LEITOR = "leitor"
    EDITOR = "editor"


class AlvoDaPermissao(StrEnum):
    """Para quem o compartilhamento vale."""

    PESSOA = "pessoa"
    EQUIPE = "equipe"
    PERFIL = "perfil"
    #: Professores que lecionam na turma, conforme a atribuição de aulas.
    TURMA = "turma"


class Arquivo(Base, ChavePrimaria, Criacao):
    __tablename__ = "arquivo"

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    #: Nulo na raiz do Drive da escola.
    pasta_id: Mapped[int | None] = mapped_column(
        ForeignKey("arquivo.id", ondelete="CASCADE"), index=True
    )
    nome: Mapped[str] = mapped_column(String(255), nullable=False)
    tipo: Mapped[TipoDeArquivo] = mapped_column(
        Enum(TipoDeArquivo, native_enum=False, length=20), nullable=False
    )
    #: Ordem de exibição dentro da pasta; empate resolve pelo nome.
    ordem: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    #: Quando falso, o compartilhamento das pastas acima deixa de valer aqui e
    #: só contam as permissões deste item. É o "compartilhamento no item" do
    #: Drive e do SharePoint, e é como a escola restringe uma pasta dentro de
    #: outra já compartilhada — os atestados dentro da pasta da secretaria, por
    #: exemplo, que são dado de saúde de menor.
    herda_permissao: Mapped[bool] = mapped_column(default=True, nullable=False)

    atualizado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    atualizado_em: Mapped[datetime | None] = mapped_column(DateTime)

    #: Identificador no Google Drive, quando a sincronização estiver ligada.
    id_no_drive: Mapped[str | None] = mapped_column(String(128), index=True)

    pasta: Mapped["Arquivo | None"] = relationship(remote_side="Arquivo.id", back_populates="itens")
    itens: Mapped[list["Arquivo"]] = relationship(
        back_populates="pasta", cascade="all, delete-orphan"
    )
    permissoes: Mapped[list["PermissaoDeArquivo"]] = relationship(
        back_populates="arquivo", cascade="all, delete-orphan", lazy="selectin"
    )


class PermissaoDeArquivo(Base, ChavePrimaria):
    """Um compartilhamento: quem alcança este arquivo, e com que papel."""

    __tablename__ = "permissao_de_arquivo"

    arquivo_id: Mapped[int] = mapped_column(
        ForeignKey("arquivo.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alvo: Mapped[AlvoDaPermissao] = mapped_column(
        Enum(AlvoDaPermissao, native_enum=False, length=20), nullable=False
    )
    papel: Mapped[PapelNoArquivo] = mapped_column(
        Enum(PapelNoArquivo, native_enum=False, length=20), nullable=False
    )

    #: Preenchido conforme o alvo; os três ficam nulos quando o alvo é a equipe.
    pessoa_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"))
    perfil: Mapped[str | None] = mapped_column(String(20))
    turma_id: Mapped[int | None] = mapped_column(ForeignKey("turma.id", ondelete="CASCADE"))

    arquivo: Mapped["Arquivo"] = relationship(back_populates="permissoes")


class PedidoDeAcesso(Base, ChavePrimaria, Criacao):
    """Quem pediu acesso a um arquivo, e se já foi atendido (RF09)."""

    __tablename__ = "pedido_de_acesso"

    arquivo_id: Mapped[int] = mapped_column(
        ForeignKey("arquivo.id", ondelete="CASCADE"), nullable=False, index=True
    )
    solicitante_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    atendido_em: Mapped[datetime | None] = mapped_column(DateTime)
    atendido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))

    arquivo: Mapped["Arquivo"] = relationship(lazy="joined")
