"""Limite de taxa simples, em memoria.

Serve para o desenvolvimento e para o piloto de uma escola. Quando o sistema
rodar em mais de um processo, trocar por Redis.
"""

import time
from collections import defaultdict, deque


class LimiteDeTaxa:
    def __init__(self, tentativas: int, janela_segundos: int) -> None:
        self.tentativas = tentativas
        self.janela = janela_segundos
        self._marcas: dict[str, deque[float]] = defaultdict(deque)

    def permitido(self, chave: str) -> bool:
        agora = time.monotonic()
        marcas = self._marcas[chave]
        while marcas and agora - marcas[0] > self.janela:
            marcas.popleft()
        if len(marcas) >= self.tentativas:
            return False
        marcas.append(agora)
        return True

    def limpar(self) -> None:
        self._marcas.clear()


#: 10 tentativas de entrada por minuto, por endereco.
limite_entrada = LimiteDeTaxa(tentativas=10, janela_segundos=60)
