"""Notificações Web Push (RF38).

O silêncio combinado com a escola é o padrão: nada das 19h às 7h nem no fim de
semana, exceto comunicado marcado como urgente. A decisão de mandar ou não é uma
função pura, para poder ser testada sem rede e sem banco.
"""

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import obter_config
from app.core.tempo import FUSO_ESCOLA, agora_utc
from app.modelos.aviso import PreferenciaNotificacao, PushInscricao

logger = logging.getLogger(__name__)

#: Poucas threads: a escola tem dezenas de aparelhos, não milhares.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="push")

FIM_DE_SEMANA = (5, 6)  # sábado e domingo


def obter_preferencia(sessao: Session, usuario_id: int) -> PreferenciaNotificacao:
    """Devolve a preferência da pessoa, criando o padrão da escola na primeira vez."""
    preferencia = sessao.get(PreferenciaNotificacao, usuario_id)
    if preferencia is None:
        preferencia = PreferenciaNotificacao(usuario_id=usuario_id)
        sessao.add(preferencia)
        sessao.flush()
    return preferencia


def dentro_do_silencio_noturno(preferencia: PreferenciaNotificacao, momento: datetime) -> bool:
    if not preferencia.silencio_noturno:
        return False
    inicio = preferencia.hora_inicio_silencio
    fim = preferencia.hora_fim_silencio
    hora = momento.hour
    if inicio == fim:
        return False
    if inicio < fim:  # janela dentro do mesmo dia
        return inicio <= hora < fim
    return hora >= inicio or hora < fim  # janela que atravessa a meia-noite


def deve_notificar_agora(
    preferencia: PreferenciaNotificacao, momento: datetime, urgente: bool = False
) -> bool:
    """RF38 - urgente passa por cima do silêncio; o resto espera o horário."""
    if urgente:
        return True
    if preferencia.silencio_fim_de_semana and momento.weekday() in FIM_DE_SEMANA:
        return False
    return not dentro_do_silencio_noturno(preferencia, momento)


def configurado() -> bool:
    config = obter_config()
    return bool(config.vapid_publica and config.vapid_privada)


def chave_publica() -> str:
    return obter_config().vapid_publica


def montar_pacote(titulo: str, corpo: str, url: str, urgente: bool = False) -> str:
    """Formato que o service worker do Angular entende e sabe exibir sozinho.

    A chave `onActionClick` é o que faz o toque na notificação abrir o app na
    tela certa, em vez de só uma aba em branco.
    """
    return json.dumps(
        {
            "notification": {
                "title": titulo,
                "body": corpo,
                "icon": "/icones/icone-192.png",
                "badge": "/icones/icone-192.png",
                "tag": url,
                "renotify": urgente,
                "requireInteraction": urgente,
                "data": {
                    "url": url,
                    "urgente": urgente,
                    "onActionClick": {
                        "default": {"operation": "navigateLastFocusedOrOpen", "url": url}
                    },
                },
            }
        },
        ensure_ascii=False,
    )


def enviar(
    sessao: Session,
    usuarios: list[int],
    *,
    titulo: str,
    corpo: str,
    url: str = "/",
    urgente: bool = False,
    momento: datetime | None = None,
) -> int:
    """Enfileira a notificação para quem aceita ser avisado agora.

    Devolve quantos aparelhos receberão o envio. Sem chaves VAPID configuradas,
    não tenta nada e devolve 0 — é o caso do desenvolvimento e dos testes.
    """
    if not usuarios or not configurado():
        return 0

    agora_local = momento or datetime.now(FUSO_ESCOLA)
    destinatarios = [
        usuario_id
        for usuario_id in set(usuarios)
        if deve_notificar_agora(obter_preferencia(sessao, usuario_id), agora_local, urgente)
    ]
    if not destinatarios:
        return 0

    inscricoes = list(
        sessao.scalars(select(PushInscricao).where(PushInscricao.usuario_id.in_(destinatarios)))
    )
    if not inscricoes:
        return 0

    pacote = montar_pacote(titulo, corpo, url, urgente)
    for inscricao in inscricoes:
        _executor.submit(
            _entregar,
            inscricao.id,
            {"endpoint": inscricao.endpoint, "keys": inscricao.chaves_json},
            pacote,
        )
    return len(inscricoes)


def _entregar(inscricao_id: int, inscricao: dict[str, Any], pacote: str) -> None:
    """Roda fora do pedido HTTP: o envio não pode atrasar a resposta ao app."""
    from pywebpush import WebPushException, webpush

    config = obter_config()
    try:
        webpush(
            subscription_info=inscricao,
            data=pacote,
            vapid_private_key=config.vapid_privada,
            vapid_claims={"sub": f"mailto:{config.vapid_contato}"},
            timeout=10,
        )
    except WebPushException as erro:
        codigo = getattr(erro.response, "status_code", None)
        logger.warning("push falhou para a inscricao %s (%s)", inscricao_id, codigo)
        _registrar_falha(inscricao_id, remover=codigo in {404, 410})
    except Exception:  # rede instável na escola é comum
        logger.exception("push falhou para a inscricao %s", inscricao_id)
        _registrar_falha(inscricao_id, remover=False)


def _registrar_falha(inscricao_id: int, *, remover: bool) -> None:
    from app.db.sessao import obter_fabrica

    with obter_fabrica()() as sessao:
        inscricao = sessao.get(PushInscricao, inscricao_id)
        if inscricao is None:
            return
        if remover:
            # O navegador cancelou a inscrição: não insistir.
            sessao.delete(inscricao)
        else:
            inscricao.falhas += 1
            inscricao.ultima_falha_em = agora_utc()
        sessao.commit()
