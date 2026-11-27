"""Entrada sem Google, só para apresentar o sistema.

O risco desta porta é ela ficar aberta onde não devia, então os testes cuidam
exatamente disso: desligada por padrão e recusada em produção.
"""

import pytest

from app.core.config import obter_config
from app.core.perfis import Perfil
from testes.conftest import criar_usuario


@pytest.fixture
def config_de_demonstracao():
    """Liga o modo só durante o teste e devolve a configuração ao estado anterior."""
    config = obter_config()
    antes = (config.modo_demonstracao, config.ambiente)
    yield config
    config.modo_demonstracao, config.ambiente = antes


def test_desligado_por_padrao(cliente, escola, banco):
    assert obter_config().modo_demonstracao is False
    resposta = cliente.post("/auth/demonstracao", json={"email": "direcao@exemplo.test"})
    assert resposta.status_code == 404


def test_saude_avisa_que_esta_desligado(cliente, escola):
    assert cliente.get("/saude").json()["modo_demonstracao"] is False


def test_ligado_permite_entrar_sem_google(cliente, escola, banco, config_de_demonstracao):
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    config_de_demonstracao.modo_demonstracao = True

    resposta = cliente.post("/auth/demonstracao", json={"email": "direcao@exemplo.test"})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["perfil"] == Perfil.DIRECAO
    assert cliente.get("/me").status_code == 200
    assert cliente.get("/saude").json()["modo_demonstracao"] is True


def test_em_producao_fica_fechado_mesmo_ligado(cliente, escola, banco, config_de_demonstracao):
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    config_de_demonstracao.modo_demonstracao = True
    config_de_demonstracao.ambiente = "producao"

    resposta = cliente.post("/auth/demonstracao", json={"email": "direcao@exemplo.test"})
    assert resposta.status_code == 404
    assert cliente.get("/saude").json()["modo_demonstracao"] is False


def test_nao_cria_usuario_novo(cliente, escola, banco, config_de_demonstracao):
    from sqlalchemy import select

    from app.modelos import Usuario

    config_de_demonstracao.modo_demonstracao = True
    resposta = cliente.post("/auth/demonstracao", json={"email": "estranho@exemplo.test"})
    assert resposta.status_code == 401
    assert resposta.json()["detail"]["codigo"] == "usuario_desconhecido"
    assert banco.scalar(select(Usuario).where(Usuario.email == "estranho@exemplo.test")) is None


def test_usuario_desativado_nao_entra(cliente, escola, banco, config_de_demonstracao):
    usuario = criar_usuario(banco, escola, "saiu@exemplo.test", Perfil.PROFESSOR)
    usuario.ativo = False
    banco.commit()
    config_de_demonstracao.modo_demonstracao = True

    assert (
        cliente.post("/auth/demonstracao", json={"email": "saiu@exemplo.test"}).status_code == 401
    )


def test_entrada_de_demonstracao_fica_na_auditoria(cliente, escola, banco, config_de_demonstracao):
    from sqlalchemy import select

    from app.modelos import Auditoria

    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    config_de_demonstracao.modo_demonstracao = True
    cliente.post("/auth/demonstracao", json={"email": "direcao@exemplo.test"})

    registro = banco.scalar(select(Auditoria).where(Auditoria.acao == "entrada_demonstracao"))
    assert registro is not None


def test_lista_de_usuarios_so_existe_com_o_modo_ligado(
    cliente, escola, banco, config_de_demonstracao
):
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    assert cliente.get("/auth/demonstracao/usuarios").status_code == 404

    config_de_demonstracao.modo_demonstracao = True
    lista = cliente.get("/auth/demonstracao/usuarios").json()
    assert [pessoa["email"] for pessoa in lista] == ["direcao@exemplo.test"]
