"""Central de avisos (RF37)."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modelos.aviso import Aviso, TipoAviso


def criar(
    sessao: Session,
    usuarios: list[int],
    *,
    tipo: TipoAviso,
    titulo: str,
    texto: str | None = None,
    link: dict[str, Any] | None = None,
) -> list[Aviso]:
    criados = []
    for usuario_id in dict.fromkeys(usuarios):
        aviso = Aviso(usuario_id=usuario_id, tipo=tipo, titulo=titulo, texto=texto, link_json=link)
        sessao.add(aviso)
        criados.append(aviso)
    if criados:
        sessao.flush()
    return criados


def nao_lidos(sessao: Session, usuario_id: int) -> int:
    return int(
        sessao.scalar(
            select(func.count(Aviso.id)).where(
                Aviso.usuario_id == usuario_id, Aviso.lido_em.is_(None)
            )
        )
        or 0
    )
