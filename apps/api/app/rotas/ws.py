"""Canal de tempo real (RF07).

O app abre um WebSocket e recebe: mensagem.nova, mensagem.status, digitando,
aviso.novo e conversa.atualizada. Pelo mesmo canal ele avisa que está digitando.
A autenticação é o mesmo cookie de sessão do resto da API.
"""

import asyncio
import contextlib
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.core.seguranca import COOKIE_SESSAO, ler_token_sessao
from app.db import sessao as banco
from app.modelos.conversa import ConversaMembro
from app.modelos.usuario import Usuario
from app.servicos import avisos as servico_de_avisos
from app.tempo_real import EVENTO_DIGITANDO, tempo_real

logger = logging.getLogger(__name__)
rotas = APIRouter()

CODIGO_SEM_SESSAO = 4401


def _carregar_usuario(token: str) -> Usuario | None:
    corpo = ler_token_sessao(token)
    if not corpo:
        return None
    with banco.obter_fabrica()() as sessao:
        usuario = sessao.get(Usuario, int(corpo["sub"]))
        if usuario is None or not usuario.ativo or usuario.pendente:
            return None
        if int(corpo.get("sv", 0)) != usuario.sessao_versao:
            return None
        sessao.expunge(usuario)
        return usuario


def _membros_da_conversa(conversa_id: int, usuario_id: int) -> list[int]:
    """Devolve os outros participantes, se a pessoa realmente estiver na conversa."""
    with banco.obter_fabrica()() as sessao:
        eu = sessao.get(ConversaMembro, {"conversa_id": conversa_id, "usuario_id": usuario_id})
        if eu is None:
            return []
        from sqlalchemy import select

        return [
            outro
            for outro in sessao.scalars(
                select(ConversaMembro.usuario_id).where(ConversaMembro.conversa_id == conversa_id)
            )
            if outro != usuario_id
        ]


def _avisos_nao_lidos(usuario_id: int) -> int:
    with banco.obter_fabrica()() as sessao:
        return servico_de_avisos.nao_lidos(sessao, usuario_id)


@rotas.websocket("/ws")
async def canal(websocket: WebSocket) -> None:
    token = websocket.cookies.get(COOKIE_SESSAO)
    usuario = await run_in_threadpool(_carregar_usuario, token) if token else None
    if usuario is None:
        await websocket.close(code=CODIGO_SEM_SESSAO, reason="sem sessao valida")
        return

    await websocket.accept()
    conexao = tempo_real.conectar(usuario.id)

    async def escrever() -> None:
        while True:
            pacote = await conexao.fila.get()
            await websocket.send_json(pacote)

    tarefa_de_escrita = asyncio.create_task(escrever())
    try:
        await websocket.send_json(
            {
                "evento": "conectado",
                "dados": {
                    "usuario_id": usuario.id,
                    "avisos_nao_lidos": await run_in_threadpool(_avisos_nao_lidos, usuario.id),
                },
            }
        )
        while True:
            recebido = await websocket.receive_json()
            if recebido.get("evento") == EVENTO_DIGITANDO:
                conversa_id = recebido.get("conversa_id")
                if isinstance(conversa_id, int):
                    outros = await run_in_threadpool(_membros_da_conversa, conversa_id, usuario.id)
                    # Lista vazia quer dizer que a pessoa não está nessa conversa:
                    # não há a quem avisar, e nada é publicado.
                    if outros:
                        tempo_real.publicar(
                            outros,
                            EVENTO_DIGITANDO,
                            {
                                "conversa_id": conversa_id,
                                "usuario_id": usuario.id,
                                "nome": usuario.nome,
                            },
                        )
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("erro no websocket do usuario %s", usuario.id)
    finally:
        tarefa_de_escrita.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa_de_escrita
        tempo_real.desconectar(conexao)
