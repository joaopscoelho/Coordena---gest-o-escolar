"""O comando que vê e arruma as contas de acesso.

Existe por causa de um caso real: o semeador não roda sobre um banco com dados,
então as contas criadas antes da entrada por senha ficavam sem senha e ninguém
conseguia entrar — e, como a API responde a mesma coisa para conta inexistente e
senha errada, parecia que a conta tinha sumido.
"""

import pytest
from sqlalchemy import select

from app import contas
from app.core import senha as cofre
from app.core.limite_taxa import limite_entrada
from app.core.perfis import Perfil
from app.modelos import Usuario
from testes.conftest import criar_usuario


@pytest.fixture(autouse=True)
def limpar_limite():
    limite_entrada.limpar()
    yield
    limite_entrada.limpar()


def test_listar_mostra_quem_esta_sem_senha(banco, escola, capsys):
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    com_senha = criar_usuario(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    com_senha.senha_hash = cofre.criar_hash("horta-da-escola-7")
    banco.commit()

    assert contas.listar(banco) == 0
    saida = capsys.readouterr()
    assert "direcao@exemplo.test" in saida.out
    assert "SEM SENHA" in saida.out
    assert "definida" in saida.out
    assert "1 conta(s) sem senha" in saida.err


def test_listar_avisa_quando_o_banco_esta_vazio(banco, escola, capsys):
    assert contas.listar(banco) == 1
    assert "app.semear" in capsys.readouterr().err


def test_define_a_senha_de_uma_conta(banco, escola):
    usuario = criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    assert usuario.senha_hash is None

    assert contas.definir("direcao@exemplo.test", "horta-da-escola-7", todas=False, sessao=banco) == 0

    banco.expire_all()
    atualizado = banco.scalar(select(Usuario).where(Usuario.email == "direcao@exemplo.test"))
    assert cofre.conferir("horta-da-escola-7", atualizado.senha_hash)
    assert atualizado.senha_definida_em is not None


def test_define_a_senha_de_todas_de_uma_vez(banco, escola):
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    criar_usuario(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)

    assert contas.definir(None, "horta-da-escola-7", todas=True, sessao=banco) == 0

    banco.expire_all()
    for usuario in banco.scalars(select(Usuario)):
        assert cofre.conferir("horta-da-escola-7", usuario.senha_hash)


def test_definir_derruba_as_sessoes_abertas(banco, escola):
    usuario = criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    versao = usuario.sessao_versao

    contas.definir("direcao@exemplo.test", "horta-da-escola-7", todas=False, sessao=banco)

    banco.expire_all()
    atualizado = banco.scalar(select(Usuario).where(Usuario.email == "direcao@exemplo.test"))
    assert atualizado.sessao_versao == versao + 1


def test_reclama_de_email_que_nao_existe(banco, escola, capsys):
    assert contas.definir("ninguem@exemplo.test", "horta-da-escola-7", todas=False, sessao=banco) == 1
    assert "Não achei" in capsys.readouterr().err


def test_recusa_senha_fraca_sem_mexer_em_nada(banco, escola, capsys):
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)

    assert contas.definir("direcao@exemplo.test", "123", todas=False, sessao=banco) == 1

    banco.expire_all()
    intacto = banco.scalar(select(Usuario).where(Usuario.email == "direcao@exemplo.test"))
    assert intacto.senha_hash is None


def test_depois_de_definir_a_pessoa_entra_pela_api(cliente, banco, escola):
    """O caminho inteiro: conta sem senha, comando, entrada pela API."""
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)

    antes = cliente.post(
        "/auth/entrar", json={"email": "direcao@exemplo.test", "senha": "horta-da-escola-7"}
    )
    assert antes.status_code == 401

    contas.definir("direcao@exemplo.test", "horta-da-escola-7", todas=False, sessao=banco)
    limite_entrada.limpar()

    depois = cliente.post(
        "/auth/entrar", json={"email": "direcao@exemplo.test", "senha": "horta-da-escola-7"}
    )
    assert depois.status_code == 200
    assert depois.json()["email"] == "direcao@exemplo.test"
