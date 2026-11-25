"""Registro de auditoria (RNF de LGPD)."""

from typing import Any

from sqlalchemy.orm import Session

from app.modelos.auditoria import Auditoria


def registrar(
    sessao: Session,
    *,
    usuario_id: int | None,
    acao: str,
    entidade: str,
    entidade_id: str | int | None = None,
    dados: dict[str, Any] | None = None,
    ip: str | None = None,
) -> Auditoria:
    linha = Auditoria(
        usuario_id=usuario_id,
        acao=acao,
        entidade=entidade,
        entidade_id=str(entidade_id) if entidade_id is not None else None,
        dados_json=dados,
        ip=ip,
    )
    sessao.add(linha)
    return linha
