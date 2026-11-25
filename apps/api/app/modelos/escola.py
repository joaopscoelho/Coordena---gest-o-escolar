from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, ChavePrimaria, Criacao


class Escola(Base, ChavePrimaria, Criacao):
    __tablename__ = "escola"

    nome: Mapped[str] = mapped_column(String(255), nullable=False)
    codigo_inep: Mapped[str | None] = mapped_column(String(12))
    dominio_google: Mapped[str | None] = mapped_column(String(120))
    #: Limites configuraveis por escola (RN10): dias para busca ativa, limite de media.
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    def configuracao(self, chave: str, padrao: Any) -> Any:
        return (self.config_json or {}).get(chave, padrao)
