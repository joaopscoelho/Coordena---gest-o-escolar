"""Base declarativa e colunas comuns."""

from datetime import datetime

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.tempo import agora_utc


class Base(DeclarativeBase):
    pass


class ChavePrimaria:
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)


class Criacao:
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora_utc, nullable=False)
