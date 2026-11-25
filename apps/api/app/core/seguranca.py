"""Sessao do app: token assinado em cookie HttpOnly + protecao CSRF (RF03, RNF)."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import obter_config

COOKIE_SESSAO = "coordena_sessao"
COOKIE_CSRF = "coordena_csrf"
CABECALHO_CSRF = "X-Coordena-CSRF"
ALGORITMO = "HS256"

METODOS_SEGUROS = {"GET", "HEAD", "OPTIONS"}


def criar_token_sessao(usuario_id: int, sessao_versao: int) -> tuple[str, datetime]:
    """Devolve o token da sessao e o momento em que ela expira."""
    config = obter_config()
    expira_em = datetime.now(UTC) + timedelta(hours=config.sessao_horas)
    corpo: dict[str, Any] = {
        "sub": str(usuario_id),
        "sv": sessao_versao,
        "exp": expira_em,
        "iat": datetime.now(UTC),
    }
    return jwt.encode(corpo, config.segredo_sessao, algorithm=ALGORITMO), expira_em


def ler_token_sessao(token: str) -> dict[str, Any] | None:
    """Le o token. Devolve None se estiver invalido ou expirado."""
    try:
        return jwt.decode(
            token,
            obter_config().segredo_sessao,
            algorithms=[ALGORITMO],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        return None


def gerar_token_csrf() -> str:
    return secrets.token_urlsafe(32)


def definir_cookies(response, token_sessao: str, token_csrf: str) -> None:
    config = obter_config()
    maximo = config.sessao_horas * 3600
    response.set_cookie(
        COOKIE_SESSAO,
        token_sessao,
        max_age=maximo,
        httponly=True,
        secure=config.cookie_seguro,
        samesite="lax",
        path="/",
    )
    # O cookie de CSRF e lido pelo JavaScript de proposito: o front-end o copia
    # para o cabecalho e o servidor compara os dois (double submit).
    response.set_cookie(
        COOKIE_CSRF,
        token_csrf,
        max_age=maximo,
        httponly=False,
        secure=config.cookie_seguro,
        samesite="lax",
        path="/",
    )


def limpar_cookies(response) -> None:
    response.delete_cookie(COOKIE_SESSAO, path="/")
    response.delete_cookie(COOKIE_CSRF, path="/")
