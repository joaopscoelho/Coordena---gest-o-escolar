from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ChavePrimaria, Criacao


class TipoAviso(StrEnum):
    COMUNICADO = "comunicado"
    MENSAGEM = "mensagem"
    MENCAO = "mencao"
    ALERTA_TURMA = "alerta_turma"
    PEDIDO_ACESSO = "pedido_acesso"
    EVENTO = "evento"
    SISTEMA = "sistema"


class Aviso(Base, ChavePrimaria, Criacao):
    """Central de avisos (RF37)."""

    __tablename__ = "aviso"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoAviso] = mapped_column(
        Enum(TipoAviso, native_enum=False, length=20, validate_strings=True), nullable=False
    )
    titulo: Mapped[str] = mapped_column(String(160), nullable=False)
    texto: Mapped[str | None] = mapped_column(String(500))
    #: Para onde o app navega ao tocar no aviso: {"conversa_id": 3, "mensagem_id": 12}.
    link_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    lido_em: Mapped[datetime | None] = mapped_column(DateTime, index=True)


class PushInscricao(Base, ChavePrimaria, Criacao):
    """Aparelho inscrito para receber notificação (RF38)."""

    __tablename__ = "push_inscricao"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    endpoint: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    chaves_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    agente: Mapped[str | None] = mapped_column(String(255))
    falhas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ultima_falha_em: Mapped[datetime | None] = mapped_column(DateTime)


class PreferenciaNotificacao(Base):
    """Quando a pessoa aceita ser incomodada (RF38).

    O padrão é o combinado com a escola: nada das 19h às 7h nem no fim de semana,
    exceto comunicado marcado como urgente.
    """

    __tablename__ = "preferencia_notificacao"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True
    )
    silencio_noturno: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    hora_inicio_silencio: Mapped[int] = mapped_column(Integer, default=19, nullable=False)
    hora_fim_silencio: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    silencio_fim_de_semana: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    resumo_diario: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
