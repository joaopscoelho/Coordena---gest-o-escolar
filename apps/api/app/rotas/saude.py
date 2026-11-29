from fastapi import APIRouter
from sqlalchemy import select, text

from app import __version__
from app.core.config import obter_config
from app.core.dependencias import SessaoBanco
from app.modelos.escola import Escola

rotas = APIRouter(tags=["saude"])


@rotas.get("/saude")
def saude(sessao: SessaoBanco) -> dict:
    escola = None
    try:
        sessao.execute(text("SELECT 1"))
        banco = "ok"
        escola = sessao.scalars(select(Escola.nome).order_by(Escola.id).limit(1)).first()
    except Exception:
        banco = "indisponivel"
    config = obter_config()
    return {
        "aplicacao": "coordena-api",
        "versao": __version__,
        "ambiente": config.ambiente,
        "banco": banco,
        "escola": escola,
        "modo_demonstracao": config.modo_demonstracao and not config.producao,
    }
