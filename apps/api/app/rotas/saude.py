from fastapi import APIRouter
from sqlalchemy import text

from app import __version__
from app.core.config import obter_config
from app.core.dependencias import SessaoBanco

rotas = APIRouter(tags=["saude"])


@rotas.get("/saude")
def saude(sessao: SessaoBanco) -> dict:
    try:
        sessao.execute(text("SELECT 1"))
        banco = "ok"
    except Exception:
        banco = "indisponivel"
    return {
        "aplicacao": "coordena-api",
        "versao": __version__,
        "ambiente": obter_config().ambiente,
        "banco": banco,
    }
