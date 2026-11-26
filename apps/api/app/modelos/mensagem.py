from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.tempo import agora_utc
from app.db.base import Base, ChavePrimaria, Criacao


class TipoMensagem(StrEnum):
    TEXTO = "texto"
    ANEXO = "anexo"
    #: Link de arquivo do Drive. O envio entra na fase 4, junto da navegação no Drive.
    ARQUIVO_DRIVE = "arquivo_drive"
    #: Registro sobre um aluno (observação, contato com a família) (RF06).
    REGISTRO = "registro"
    #: Alerta de frequência jogado na conversa da turma (fase 2).
    ALERTA = "alerta"
    #: Texto do próprio sistema: "a turma foi criada", "X entrou no grupo".
    SISTEMA = "sistema"
    #: Comunicado oficial da direção (RF10).
    COMUNICADO = "comunicado"


class Mensagem(Base, ChavePrimaria):
    __tablename__ = "mensagem"

    conversa_id: Mapped[int] = mapped_column(
        ForeignKey("conversa.id", ondelete="CASCADE"), nullable=False, index=True
    )
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"), index=True)
    tipo: Mapped[TipoMensagem] = mapped_column(
        Enum(TipoMensagem, native_enum=False, length=20, validate_strings=True),
        nullable=False,
        default=TipoMensagem.TEXTO,
    )
    #: Conteúdo conforme o tipo: {"texto": ...}, {"anexo_id": ...}, {"aluno_id": ...}.
    conteudo_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    criada_em: Mapped[datetime] = mapped_column(
        DateTime, default=agora_utc, nullable=False, index=True
    )
    editada_em: Mapped[datetime | None] = mapped_column(DateTime)
    removida_em: Mapped[datetime | None] = mapped_column(DateTime)

    autor: Mapped["Usuario | None"] = relationship(lazy="joined")  # noqa: F821
    comunicado: Mapped["Comunicado | None"] = relationship(
        back_populates="mensagem", cascade="all, delete-orphan", uselist=False, lazy="joined"
    )
    anexos: Mapped[list["Anexo"]] = relationship(back_populates="mensagem", lazy="selectin")

    @property
    def texto(self) -> str:
        return str((self.conteudo_json or {}).get("texto") or "")


class Comunicado(Base):
    """Dados próprios de um comunicado oficial (RF10).

    Fica numa tabela à parte, e não dentro de `conteudo_json`, porque prazo e
    pedido de confirmação são consultados em lista ("o que falta confirmar?").
    """

    __tablename__ = "comunicado"

    mensagem_id: Mapped[int] = mapped_column(
        ForeignKey("mensagem.id", ondelete="CASCADE"), primary_key=True
    )
    titulo: Mapped[str] = mapped_column(String(160), nullable=False)
    prazo: Mapped[date | None] = mapped_column(Date)
    pede_confirmacao: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Comunicado urgente atravessa o silêncio da noite e do fim de semana (RF38).
    urgente: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    mensagem: Mapped["Mensagem"] = relationship(back_populates="comunicado")


class MensagemStatus(Base):
    """Entregue e lido, por pessoa (RF07)."""

    __tablename__ = "mensagem_status"

    mensagem_id: Mapped[int] = mapped_column(
        ForeignKey("mensagem.id", ondelete="CASCADE"), primary_key=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True
    )
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime)
    lida_em: Mapped[datetime | None] = mapped_column(DateTime)


class ComunicadoLeitura(Base):
    """Confirmação explícita de leitura de comunicado (RF11).

    É diferente de `mensagem_status.lida_em`: ali a mensagem apareceu na tela, aqui
    a pessoa declarou que leu e está ciente.
    """

    __tablename__ = "comunicado_leitura"

    mensagem_id: Mapped[int] = mapped_column(
        ForeignKey("mensagem.id", ondelete="CASCADE"), primary_key=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True
    )
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime)
    lembrado_em: Mapped[datetime | None] = mapped_column(DateTime)

    usuario: Mapped["Usuario"] = relationship(lazy="joined")  # noqa: F821


class Anexo(Base, ChavePrimaria, Criacao):
    """Arquivo enviado do aparelho (RF06). Documento de justificativa usa a mesma tabela."""

    __tablename__ = "anexo"

    mensagem_id: Mapped[int | None] = mapped_column(
        ForeignKey("mensagem.id", ondelete="CASCADE"), index=True
    )
    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    nome: Mapped[str] = mapped_column(String(255), nullable=False)
    tamanho: Mapped[int] = mapped_column(nullable=False)
    tipo_mime: Mapped[str] = mapped_column(String(120), nullable=False)
    caminho_storage: Mapped[str] = mapped_column(String(512), nullable=False)

    mensagem: Mapped["Mensagem | None"] = relationship(back_populates="anexos")
