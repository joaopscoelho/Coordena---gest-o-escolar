"""Validacao do ID token do Google (RF01).

O front-end faz a entrada com o Google e manda o ID token para a API; o servidor
confere a assinatura, o publico (nosso client id) e o dominio institucional.
Fica atras de uma classe para que os testes possam substituir por um verificador
de mentira, sem chamar o Google.
"""

from dataclasses import dataclass

from google.auth.transport import requests as transporte_google
from google.oauth2 import id_token as id_token_google

from app.core.config import obter_config


@dataclass(frozen=True, slots=True)
class ContaGoogle:
    sub: str
    email: str
    nome: str
    foto_url: str | None
    dominio: str | None
    email_verificado: bool

    @property
    def dominio_do_email(self) -> str:
        return self.email.split("@")[-1].lower()


class TokenGoogleInvalido(Exception):
    pass


class VerificadorGoogle:
    """Verificador de verdade, que fala com o Google."""

    def verificar(self, credencial: str) -> ContaGoogle:
        config = obter_config()
        if not config.google_client_id:
            raise TokenGoogleInvalido("COORDENA_GOOGLE_CLIENT_ID nao esta configurado no servidor.")
        try:
            dados = id_token_google.verify_oauth2_token(
                credencial, transporte_google.Request(), config.google_client_id
            )
        except Exception as erro:  # a biblioteca levanta ValueError para tudo
            raise TokenGoogleInvalido(str(erro)) from erro

        if not dados.get("sub") or not dados.get("email"):
            raise TokenGoogleInvalido("O token do Google nao trouxe sub ou email.")

        return ContaGoogle(
            sub=str(dados["sub"]),
            email=str(dados["email"]).lower(),
            nome=str(dados.get("name") or dados.get("email")),
            foto_url=dados.get("picture"),
            dominio=(dados.get("hd") or "").lower() or None,
            email_verificado=bool(dados.get("email_verified", False)),
        )


_verificador = VerificadorGoogle()


def obter_verificador() -> VerificadorGoogle:
    """Dependencia do FastAPI; os testes trocam por outra implementacao."""
    return _verificador


def dominio_autorizado(conta: ContaGoogle) -> bool:
    """RF01 - so entram contas do dominio institucional."""
    dominios = obter_config().lista_dominios
    if not dominios:
        return True
    candidatos = {conta.dominio_do_email}
    if conta.dominio:
        candidatos.add(conta.dominio)
    return any(candidato in dominios for candidato in candidatos)
