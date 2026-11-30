"""Coordena - aplicacao FastAPI."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.core.config import obter_config
from app.core.seguranca import (
    COOKIE_SESSAO,
    criar_token_sessao,
    definir_cookies,
    gerar_token_csrf,
    ler_token_sessao,
)
from app.rotas import (
    alunos,
    anexos,
    arquivos,
    auth,
    avisos,
    calendario,
    comunicados,
    conversas,
    frequencia,
    importacoes,
    saude,
    turmas,
    usuarios,
    ws,
)
from app.tempo_real import tempo_real

config = obter_config()


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    """O gerenciador de tempo real precisa do laço de eventos para publicar
    eventos a partir das rotas, que rodam em threads."""
    tempo_real.registrar_laco(asyncio.get_running_loop())
    yield


app = FastAPI(
    lifespan=ciclo_de_vida,
    title="Coordena",
    description=(
        "Comunicacao da equipe e acompanhamento de frequencia para escolas da "
        "rede estadual de Minas Gerais."
    ),
    version=__version__,
    docs_url=None if config.producao else "/docs",
    redoc_url=None,
    openapi_url=None if config.producao else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.lista_origens,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def cabecalhos_de_seguranca(pedido: Request, seguir):
    resposta = await seguir(pedido)
    resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
    resposta.headers.setdefault("Referrer-Policy", "same-origin")
    resposta.headers.setdefault("X-Frame-Options", "DENY")
    return resposta


@app.middleware("http")
async def renovar_sessao(pedido: Request, seguir):
    """RF03 - estende a sessao quando falta menos de um terco do tempo."""
    resposta = await seguir(pedido)
    usuario_id = getattr(pedido.state, "usuario_id", None)
    if usuario_id is None or resposta.status_code >= 400:
        return resposta

    token = pedido.cookies.get(COOKIE_SESSAO)
    corpo = ler_token_sessao(token) if token else None
    if not corpo:
        return resposta

    expira_em = datetime.fromtimestamp(int(corpo["exp"]), tz=UTC)
    restante = (expira_em - datetime.now(UTC)).total_seconds()
    if restante < config.sessao_horas * 3600 / 3:
        novo, _ = criar_token_sessao(usuario_id, int(corpo.get("sv", 1)))
        definir_cookies(resposta, novo, pedido.cookies.get("coordena_csrf") or gerar_token_csrf())
    return resposta


@app.exception_handler(500)
async def erro_inesperado(pedido: Request, erro: Exception):  # pragma: no cover
    return JSONResponse(
        status_code=500,
        content={"detail": {"codigo": "erro_interno", "mensagem": "Algo deu errado aqui."}},
    )


app.include_router(saude.rotas)
app.include_router(auth.rotas)
app.include_router(turmas.rotas)
app.include_router(alunos.rotas)
app.include_router(usuarios.rotas)
app.include_router(conversas.rotas)
app.include_router(comunicados.rotas)
app.include_router(anexos.rotas)
app.include_router(avisos.rotas)
app.include_router(frequencia.rotas)
app.include_router(calendario.rotas)
app.include_router(importacoes.rotas)
app.include_router(arquivos.rotas)
app.include_router(ws.rotas)
