"""Datas e horas.

O banco guarda sempre UTC (sem fuso). A conversao para o horario de Brasilia
acontece aqui, nunca no SQL - foi a decisao tomada no escopo (secao 3).
"""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

FUSO_ESCOLA = ZoneInfo("America/Sao_Paulo")


def agora_utc() -> datetime:
    """Momento atual em UTC, sem fuso, pronto para gravar no MySQL."""
    return datetime.now(UTC).replace(tzinfo=None)


def para_fuso_escola(momento: datetime) -> datetime:
    """Converte um instante gravado em UTC para o horario de Brasilia."""
    return momento.replace(tzinfo=UTC).astimezone(FUSO_ESCOLA)


def hoje_na_escola() -> date:
    """Data de hoje no horario da escola (evita virar o dia por causa do UTC)."""
    return datetime.now(FUSO_ESCOLA).date()
