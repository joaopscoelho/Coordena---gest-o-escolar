"""Dependencias do FastAPI: sessao do usuario, perfis e CSRF."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.perfis import Perfil
from app.core.seguranca import (
    CABECALHO_CSRF,
    COOKIE_CSRF,
    COOKIE_SESSAO,
    METODOS_SEGUROS,
    ler_token_sessao,
)
from app.core.tempo import agora_utc
from app.db.sessao import obter_sessao
from app.modelos.usuario import Usuario

SessaoBanco = Annotated[Session, Depends(obter_sessao)]


def endereco_do_pedido(pedido: Request) -> str | None:
    encaminhado = pedido.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return pedido.client.host if pedido.client else None


def exigir_csrf(pedido: Request) -> None:
    """Double submit cookie: o cabecalho tem de bater com o cookie."""
    if pedido.method in METODOS_SEGUROS:
        return
    do_cookie = pedido.cookies.get(COOKIE_CSRF)
    do_cabecalho = pedido.headers.get(CABECALHO_CSRF)
    if not do_cookie or not do_cabecalho or do_cookie != do_cabecalho:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"codigo": "csrf_invalido", "mensagem": "Recarregue a pagina e tente de novo."},
        )


def usuario_da_sessao(pedido: Request, sessao: SessaoBanco) -> Usuario:
    """Le o cookie e devolve o usuario. 401 se nao houver sessao valida."""
    token = pedido.cookies.get(COOKIE_SESSAO)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "sem_sessao", "mensagem": "Entre com a sua conta institucional."},
        )

    corpo = ler_token_sessao(token)
    if not corpo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "sessao_expirada", "mensagem": "A sua sessao expirou."},
        )

    usuario = sessao.get(Usuario, int(corpo["sub"]))
    if usuario is None or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "usuario_inativo", "mensagem": "Este acesso foi desativado."},
        )

    # RF03 - sair em todos os dispositivos invalida os tokens antigos.
    if int(corpo.get("sv", 0)) != usuario.sessao_versao:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "sessao_encerrada", "mensagem": "A sessao foi encerrada."},
        )

    # Marca para o middleware renovar o cookie quando ele estiver perto do fim.
    pedido.state.usuario_id = usuario.id
    pedido.state.sessao_expira = corpo.get("exp")
    return usuario


UsuarioDaSessao = Annotated[Usuario, Depends(usuario_da_sessao)]


def usuario_aprovado(usuario: UsuarioDaSessao) -> Usuario:
    """Bloqueia quem ainda esta com perfil pendente (RF02)."""
    if usuario.pendente:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "codigo": "perfil_pendente",
                "mensagem": "A direcao ainda vai liberar o seu acesso.",
            },
        )
    return usuario


UsuarioAprovado = Annotated[Usuario, Depends(usuario_aprovado)]


def exigir_perfis(*perfis: Perfil) -> Callable[[Usuario], Usuario]:
    permitidos = set(perfis)

    def verificar(usuario: UsuarioAprovado) -> Usuario:
        if usuario.perfil not in permitidos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "codigo": "sem_permissao",
                    "mensagem": "O seu perfil nao tem acesso a esta parte do sistema.",
                },
            )
        return usuario

    return verificar


def turmas_visiveis(usuario: Usuario) -> list[int] | None:
    """RF18 - None significa "todas as turmas"; lista significa so estas."""
    from app.core.perfis import ve_todas_as_turmas

    if ve_todas_as_turmas(usuario.perfil):
        return None
    return usuario.ids_das_turmas


def marcar_acesso(sessao: Session, usuario: Usuario) -> None:
    usuario.ultimo_acesso_em = agora_utc()
    sessao.add(usuario)


def buscar_usuario_por_email(sessao: Session, escola_id: int, email: str) -> Usuario | None:
    return sessao.scalar(
        select(Usuario).where(Usuario.escola_id == escola_id, Usuario.email == email.lower())
    )
