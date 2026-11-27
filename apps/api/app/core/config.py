"""Configuracao da aplicacao, lida de variaveis de ambiente (prefixo COORDENA_)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


def _lista(valor: str) -> list[str]:
    return [parte.strip() for parte in valor.split(",") if parte.strip()]


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="COORDENA_",
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ambiente: str = "desenvolvimento"
    segredo_sessao: str = "troque-esta-chave-em-producao"

    banco_url: str = "mysql+pymysql://coordena:coordena@localhost:3306/coordena?charset=utf8mb4"

    origens_permitidas: str = "http://localhost:4200"
    url_publica: str = "http://localhost:4200"

    # Entrada com Google (RF01)
    google_client_id: str = ""
    dominios_autorizados: str = "educacao.mg.gov.br"
    emails_direcao: str = ""

    # Escola atendida por esta instalacao
    escola_nome: str = "Escola Estadual Exemplo"
    escola_inep: str = "00000000"

    # Sessao (RF03)
    sessao_horas: int = 12
    cookie_seguro: bool = False

    # Notificacoes Web Push (RF38). Gere as chaves com: python -m app.vapid
    vapid_publica: str = ""
    vapid_privada: str = ""
    vapid_contato: str = "coordena@exemplo.test"

    # Modo de demonstracao: permite entrar sem Google, escolhendo um usuario ja
    # cadastrado. Serve para apresentar o sistema antes de a SEE-MG liberar o app
    # no Google Workspace. NUNCA em producao - o proprio codigo recusa.
    modo_demonstracao: bool = False

    # Anexos de mensagens (RF06)
    pasta_anexos: str = "./dados/anexos"
    anexo_tamanho_maximo_mb: int = 15

    @property
    def producao(self) -> bool:
        return self.ambiente.lower() in {"producao", "production", "prod"}

    @property
    def lista_origens(self) -> list[str]:
        return _lista(self.origens_permitidas)

    @property
    def lista_dominios(self) -> list[str]:
        return [dominio.lower().lstrip("@") for dominio in _lista(self.dominios_autorizados)]

    @property
    def lista_emails_direcao(self) -> list[str]:
        return [email.lower() for email in _lista(self.emails_direcao)]


@lru_cache
def obter_config() -> Configuracoes:
    return Configuracoes()
