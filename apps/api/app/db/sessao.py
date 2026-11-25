"""Conexao com o banco e a dependencia de sessao usada pelas rotas."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import obter_config


@lru_cache
def obter_engine() -> Engine:
    config = obter_config()
    extras: dict = {"pool_pre_ping": True, "future": True}
    if config.banco_url.startswith("mysql"):
        extras.update(pool_recycle=1800, pool_size=10, max_overflow=20)
    return create_engine(config.banco_url, **extras)


@lru_cache
def obter_fabrica() -> sessionmaker[Session]:
    return sessionmaker(bind=obter_engine(), autoflush=False, expire_on_commit=False)


def obter_sessao() -> Iterator[Session]:
    sessao = obter_fabrica()()
    try:
        yield sessao
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    finally:
        sessao.close()
