from typing import Any

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ChavePrimaria, Criacao


class Auditoria(Base, ChavePrimaria, Criacao):
    """Quem leu e quem alterou o que (RNF de LGPD)."""

    __tablename__ = "auditoria"

    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"), index=True)
    acao: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entidade: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entidade_id: Mapped[str | None] = mapped_column(String(64))
    dados_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    ip: Mapped[str | None] = mapped_column(String(45))
