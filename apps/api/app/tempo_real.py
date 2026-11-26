"""Entrega em tempo real pelo WebSocket (RF07).

Cada aparelho conectado tem uma fila. As rotas, que são síncronas e rodam numa
thread do pool, chamam `publicar`, que empurra o evento para as filas pelo laço
de eventos — por isso o gerenciador guarda uma referência ao laço.
"""

import asyncio
import contextlib
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

#: Eventos que o servidor manda para o app.
EVENTO_MENSAGEM_NOVA = "mensagem.nova"
EVENTO_MENSAGEM_STATUS = "mensagem.status"
EVENTO_DIGITANDO = "digitando"
EVENTO_AVISO_NOVO = "aviso.novo"
EVENTO_CONVERSA_ATUALIZADA = "conversa.atualizada"


@dataclass
class Conexao:
    usuario_id: int
    fila: asyncio.Queue[dict[str, Any]] = field(default_factory=lambda: asyncio.Queue(maxsize=200))


class GerenciadorDeTempoReal:
    def __init__(self) -> None:
        self._conexoes: dict[int, list[Conexao]] = {}
        self._laco: asyncio.AbstractEventLoop | None = None
        #: Guardado só para os testes conferirem o que foi publicado.
        self.ultimos_eventos: list[dict[str, Any]] = []

    def registrar_laco(self, laco: asyncio.AbstractEventLoop) -> None:
        self._laco = laco

    def conectar(self, usuario_id: int) -> Conexao:
        conexao = Conexao(usuario_id=usuario_id)
        self._conexoes.setdefault(usuario_id, []).append(conexao)
        return conexao

    def desconectar(self, conexao: Conexao) -> None:
        lista = self._conexoes.get(conexao.usuario_id, [])
        if conexao in lista:
            lista.remove(conexao)
        if not lista:
            self._conexoes.pop(conexao.usuario_id, None)

    def esta_online(self, usuario_id: int) -> bool:
        return bool(self._conexoes.get(usuario_id))

    def publicar(
        self,
        usuarios: Iterable[int],
        evento: str,
        dados: dict[str, Any],
        sem: int | None = None,
    ) -> None:
        """Manda um evento para as pessoas indicadas. `sem` deixa alguém de fora."""
        pacote = {"evento": evento, "dados": dados}
        self.ultimos_eventos.append(pacote)
        del self.ultimos_eventos[:-50]

        for usuario_id in set(usuarios):
            if usuario_id == sem:
                continue
            for conexao in list(self._conexoes.get(usuario_id, [])):
                self._enfileirar(conexao, pacote)

    def _enfileirar(self, conexao: Conexao, pacote: dict[str, Any]) -> None:
        def colocar() -> None:
            try:
                conexao.fila.put_nowait(pacote)
            except asyncio.QueueFull:
                logger.warning(
                    "fila cheia para o usuario %s; evento descartado", conexao.usuario_id
                )

        if self._laco is None:
            return
        # RuntimeError acontece quando o laço já fechou (servidor desligando).
        with contextlib.suppress(RuntimeError):
            self._laco.call_soon_threadsafe(colocar)


#: Instância única usada pelas rotas.
tempo_real = GerenciadorDeTempoReal()
