"""Base dos testes.

Nada de dados reais: todos os e-mails e nomes aqui sao inventados (LGPD).
Os testes rodam em SQLite na memoria e com um verificador de token do Google
de mentira, para nao depender de rede.
"""

import os
import tempfile

os.environ.update(
    COORDENA_AMBIENTE="teste",
    COORDENA_SEGREDO_SESSAO="segredo-de-teste-bem-comprido-para-o-jwt",
    COORDENA_BANCO_URL="sqlite+pysqlite:///:memory:",
    COORDENA_GOOGLE_CLIENT_ID="cliente-de-teste.apps.googleusercontent.com",
    COORDENA_DOMINIOS_AUTORIZADOS="exemplo.test",
    COORDENA_EMAILS_DIRECAO="direcao@exemplo.test",
    COORDENA_ESCOLA_NOME="Escola Estadual Ficticia",
    COORDENA_SESSAO_HORAS="12",
    COORDENA_COOKIE_SEGURO="false",
    # Anexos dos testes ficam fora do repositorio.
    COORDENA_PASTA_ANEXOS=tempfile.mkdtemp(prefix="coordena-anexos-"),
    COORDENA_ANEXO_TAMANHO_MAXIMO_MB="1",
)

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.limite_taxa import limite_entrada  # noqa: E402
from app.core.perfis import Perfil  # noqa: E402
from app.core.seguranca import CABECALHO_CSRF, COOKIE_CSRF  # noqa: E402
from app.db import sessao as banco_do_app  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.sessao import obter_sessao  # noqa: E402
from app.main import app  # noqa: E402
from app.modelos import Escola, Turma, Usuario, UsuarioTurma  # noqa: E402
from app.servicos.google import ContaGoogle, obter_verificador  # noqa: E402
from app.tempo_real import tempo_real  # noqa: E402

PREFIXO_TOKEN = "token-de-teste-para-"


class VerificadorDeMentira:
    """Aceita tokens no formato "token-de-teste-para-<email>"."""

    def verificar(self, credencial: str) -> ContaGoogle:
        from app.servicos.google import TokenGoogleInvalido

        if not credencial.startswith(PREFIXO_TOKEN):
            raise TokenGoogleInvalido("token fora do formato de teste")
        email = credencial.removeprefix(PREFIXO_TOKEN).lower()
        dominio = email.split("@")[-1]
        return ContaGoogle(
            sub=f"google-sub-{email}",
            email=email,
            nome=email.split("@")[0].replace(".", " ").title(),
            foto_url=None,
            dominio=dominio,
            email_verificado=True,
        )


def token_de(email: str) -> str:
    return f"{PREFIXO_TOKEN}{email}"


@pytest.fixture
def fabrica_de_sessao() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def banco(fabrica_de_sessao) -> Iterator[Session]:
    sessao = fabrica_de_sessao()
    yield sessao
    sessao.close()


@pytest.fixture
def cliente(fabrica_de_sessao) -> Iterator[TestClient]:
    def sessao_de_teste() -> Iterator[Session]:
        sessao = fabrica_de_sessao()
        try:
            yield sessao
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise
        finally:
            sessao.close()

    app.dependency_overrides[obter_sessao] = sessao_de_teste
    app.dependency_overrides[obter_verificador] = VerificadorDeMentira
    limite_entrada.limpar()
    tempo_real.ultimos_eventos.clear()

    # O WebSocket e o envio de push abrem sessao fora do pedido HTTP: apontam para
    # o mesmo banco de teste.
    fabrica_original = banco_do_app.obter_fabrica
    banco_do_app.obter_fabrica = lambda: fabrica_de_sessao  # type: ignore[assignment]
    try:
        with TestClient(app) as testador:
            yield testador
    finally:
        banco_do_app.obter_fabrica = fabrica_original  # type: ignore[assignment]
        app.dependency_overrides.clear()


@pytest.fixture
def escola(banco) -> Escola:
    escola = Escola(nome="Escola Estadual Ficticia", codigo_inep="31000000", config_json={})
    banco.add(escola)
    banco.commit()
    return escola


@pytest.fixture
def turmas(banco, escola) -> list[Turma]:
    criadas = [
        Turma(
            escola_id=escola.id,
            codigo_externo="2079510",
            serie="1º",
            etapa="EM",
            numero=5,
            nome_exibicao="1º EM 5",
            ano_letivo=2026,
        ),
        Turma(
            escola_id=escola.id,
            codigo_externo="2084339",
            serie="9º",
            etapa="EF AF",
            numero=1,
            nome_exibicao="9º EF AF 1",
            ano_letivo=2026,
        ),
    ]
    banco.add_all(criadas)
    banco.commit()
    return criadas


def criar_usuario(
    banco: Session,
    escola: Escola,
    email: str,
    perfil: Perfil,
    turmas_do_usuario: list[Turma] | None = None,
) -> Usuario:
    usuario = Usuario(
        escola_id=escola.id,
        email=email,
        # Mesmo nome que o verificador de mentira devolve, para que entrar no app
        # não mude o nome de quem foi criado direto no banco.
        nome=email.split("@")[0].replace(".", " ").title(),
        perfil=perfil,
        google_sub=f"google-sub-{email}",
    )
    banco.add(usuario)
    banco.flush()
    for turma in turmas_do_usuario or []:
        banco.add(UsuarioTurma(usuario_id=usuario.id, turma_id=turma.id, disciplina="Matemática"))
    banco.commit()
    return usuario


def entrar(cliente: TestClient, email: str) -> dict:
    """Entra no app e deixa o cliente pronto para pedidos que alteram dados."""
    resposta = cliente.post("/auth/google", json={"credencial": token_de(email)})
    assert resposta.status_code == 200, resposta.text
    cliente.headers[CABECALHO_CSRF] = cliente.cookies.get(COOKIE_CSRF)
    return resposta.json()


def entrar_com_senha(cliente: TestClient, email: str, senha: str) -> dict:
    """Entra por e-mail e senha e deixa o cliente pronto para pedidos que alteram dados."""
    resposta = cliente.post("/auth/entrar", json={"email": email, "senha": senha})
    assert resposta.status_code == 200, resposta.text
    cliente.headers[CABECALHO_CSRF] = cliente.cookies.get(COOKIE_CSRF)
    return resposta.json()


@pytest.fixture
def equipe(banco, escola, turmas) -> dict[str, Usuario]:
    """Direção, especialista, secretaria e dois professores, cada um com suas turmas."""
    return {
        "direcao": criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO),
        "especialista": criar_usuario(
            banco, escola, "especialista@exemplo.test", Perfil.ESPECIALISTA
        ),
        "secretaria": criar_usuario(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA),
        "professor_em": criar_usuario(
            banco, escola, "professor.em@exemplo.test", Perfil.PROFESSOR, [turmas[0]]
        ),
        "professor_ef": criar_usuario(
            banco, escola, "professor.ef@exemplo.test", Perfil.PROFESSOR, [turmas[1]]
        ),
    }


def eventos_do_tipo(evento: str) -> list[dict]:
    """Eventos de tempo real publicados desde o início do teste."""
    return [item["dados"] for item in tempo_real.ultimos_eventos if item["evento"] == evento]
