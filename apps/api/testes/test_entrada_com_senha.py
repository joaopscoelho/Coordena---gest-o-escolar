"""Entrada por e-mail e senha.

É a porta de entrada do app, então os testes cuidam do que dá errado: senha
guardada em claro, resposta que entrega quem tem conta, conta desativada, e
tentativa sem fim.
"""

import pytest
from sqlalchemy import select

from app.core import senha as cofre
from app.core.limite_taxa import limite_entrada
from app.core.perfis import Perfil
from app.modelos import Auditoria, Usuario
from testes.conftest import criar_usuario, entrar_com_senha

SENHA = "horta-da-escola-2026"


@pytest.fixture(autouse=True)
def limpar_limite():
    limite_entrada.limpar()
    yield
    limite_entrada.limpar()


def com_senha(banco, escola, email: str, perfil=Perfil.DIRECAO, senha: str = SENHA) -> Usuario:
    usuario = criar_usuario(banco, escola, email, perfil)
    usuario.senha_hash = cofre.criar_hash(senha)
    banco.commit()
    return usuario


# --------------------------------------------------------------- o hash em si


def test_a_senha_nao_fica_guardada_em_claro(banco, escola):
    usuario = com_senha(banco, escola, "direcao@exemplo.test")
    assert SENHA not in (usuario.senha_hash or "")
    assert usuario.senha_hash.startswith("scrypt$")


def test_duas_contas_com_a_mesma_senha_tem_hash_diferente(banco, escola):
    um = com_senha(banco, escola, "a@exemplo.test")
    outro = com_senha(banco, escola, "b@exemplo.test", Perfil.PROFESSOR)
    assert um.senha_hash != outro.senha_hash


def test_confere_aceita_a_certa_e_recusa_a_errada():
    guardado = cofre.criar_hash(SENHA)
    assert cofre.conferir(SENHA, guardado) is True
    assert cofre.conferir(SENHA + "x", guardado) is False
    assert cofre.conferir("", guardado) is False
    assert cofre.conferir(SENHA, None) is False
    assert cofre.conferir(SENHA, "coisa-qualquer") is False


def test_senha_fraca_e_recusada():
    assert cofre.problema("abc") is not None
    assert cofre.problema("aaaaaaaaaaaa") is not None
    assert cofre.problema("marina-silva-01", email="marina@x.test") is not None
    assert cofre.problema("Marina12345", nome="Marina Silva") is not None
    assert cofre.problema(" espaco-na-ponta ") is not None
    assert cofre.problema(SENHA) is None


# --------------------------------------------------------------- entrar


def test_entra_com_a_senha_certa(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    resposta = cliente.post(
        "/auth/entrar", json={"email": "direcao@exemplo.test", "senha": SENHA}
    )
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["perfil"] == Perfil.DIRECAO
    assert cliente.get("/me").status_code == 200


def test_o_email_pode_vir_com_maiuscula_ou_espaco(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    resposta = cliente.post(
        "/auth/entrar", json={"email": "  Direcao@Exemplo.TEST ", "senha": SENHA}
    )
    assert resposta.status_code == 200


def test_senha_errada_nao_entra(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    resposta = cliente.post(
        "/auth/entrar", json={"email": "direcao@exemplo.test", "senha": "outra-senha-aqui"}
    )
    assert resposta.status_code == 401
    assert cliente.get("/me").status_code == 401


def test_nao_entrega_quem_tem_conta(cliente, escola, banco):
    """E-mail que não existe e senha errada devolvem exatamente a mesma coisa."""
    com_senha(banco, escola, "direcao@exemplo.test")
    existe = cliente.post(
        "/auth/entrar", json={"email": "direcao@exemplo.test", "senha": "errada-mesmo-1"}
    )
    nao_existe = cliente.post(
        "/auth/entrar", json={"email": "ninguem@exemplo.test", "senha": "errada-mesmo-1"}
    )
    assert existe.status_code == nao_existe.status_code == 401
    assert existe.json() == nao_existe.json()


def test_conta_sem_senha_definida_nao_entra(cliente, escola, banco):
    criar_usuario(banco, escola, "sogoogle@exemplo.test", Perfil.PROFESSOR)
    resposta = cliente.post(
        "/auth/entrar", json={"email": "sogoogle@exemplo.test", "senha": SENHA}
    )
    assert resposta.status_code == 401


def test_conta_desativada_nao_entra(cliente, escola, banco):
    usuario = com_senha(banco, escola, "saiu@exemplo.test", Perfil.PROFESSOR)
    usuario.ativo = False
    banco.commit()
    resposta = cliente.post("/auth/entrar", json={"email": "saiu@exemplo.test", "senha": SENHA})
    assert resposta.status_code == 401


def test_tentativa_recusada_fica_na_auditoria(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    cliente.post("/auth/entrar", json={"email": "direcao@exemplo.test", "senha": "nao-e-essa-1"})
    registro = banco.scalar(
        select(Auditoria).where(Auditoria.acao == "entrada_recusada")
    )
    assert registro is not None
    assert registro.dados_json["motivo"] == "credenciais_invalidas"


def test_muitas_tentativas_na_mesma_conta_sao_barradas(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    for _ in range(10):
        cliente.post("/auth/entrar", json={"email": "direcao@exemplo.test", "senha": "errada-1"})
    resposta = cliente.post(
        "/auth/entrar", json={"email": "direcao@exemplo.test", "senha": SENHA}
    )
    assert resposta.status_code == 429


# --------------------------------------------------------------- trocar a senha


def test_troca_a_propria_senha(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    entrar_com_senha(cliente, "direcao@exemplo.test", SENHA)

    nova = "feira-de-ciencias-9"
    resposta = cliente.post(
        "/auth/senha", json={"senha_atual": SENHA, "senha_nova": nova}
    )
    assert resposta.status_code == 200, resposta.text

    limite_entrada.limpar()
    assert (
        cliente.post("/auth/entrar", json={"email": "direcao@exemplo.test", "senha": SENHA})
    ).status_code == 401
    assert (
        cliente.post("/auth/entrar", json={"email": "direcao@exemplo.test", "senha": nova})
    ).status_code == 200


def test_trocar_a_senha_derruba_as_outras_sessoes(cliente, escola, banco):
    usuario = com_senha(banco, escola, "direcao@exemplo.test")
    versao_antes = usuario.sessao_versao
    entrar_com_senha(cliente, "direcao@exemplo.test", SENHA)
    cliente.post("/auth/senha", json={"senha_atual": SENHA, "senha_nova": "feira-de-ciencias-9"})
    banco.refresh(usuario)
    assert usuario.sessao_versao == versao_antes + 1


def test_nao_troca_sem_a_senha_atual(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    entrar_com_senha(cliente, "direcao@exemplo.test", SENHA)
    resposta = cliente.post(
        "/auth/senha", json={"senha_atual": "chute-errado-1", "senha_nova": "feira-de-ciencias-9"}
    )
    assert resposta.status_code == 400
    assert resposta.json()["detail"]["codigo"] == "senha_atual_errada"


def test_nao_aceita_senha_nova_fraca(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    entrar_com_senha(cliente, "direcao@exemplo.test", SENHA)
    resposta = cliente.post("/auth/senha", json={"senha_atual": SENHA, "senha_nova": "123"})
    assert resposta.status_code == 400
    assert resposta.json()["detail"]["codigo"] == "senha_fraca"


def test_so_troca_estando_dentro(cliente, escola, banco):
    """Sem sessão, o pedido nem passa da checagem de CSRF."""
    resposta = cliente.post("/auth/senha", json={"senha_nova": "feira-de-ciencias-9"})
    assert resposta.status_code in (401, 403)


# --------------------------------------------------------------- a direção define


def test_a_direcao_define_a_senha_de_alguem(cliente, escola, banco):
    com_senha(banco, escola, "direcao@exemplo.test")
    novo = criar_usuario(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    entrar_com_senha(cliente, "direcao@exemplo.test", SENHA)

    resposta = cliente.post(
        f"/usuarios/{novo.id}/senha", json={"senha_nova": "primeira-senha-77"}
    )
    assert resposta.status_code == 200, resposta.text

    cliente.post("/auth/sair")
    limite_entrada.limpar()
    entrada = cliente.post(
        "/auth/entrar", json={"email": "professor@exemplo.test", "senha": "primeira-senha-77"}
    )
    assert entrada.status_code == 200


def test_professor_nao_define_senha_de_ninguem(cliente, escola, banco):
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    alvo = criar_usuario(banco, escola, "outro@exemplo.test", Perfil.PROFESSOR)
    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)

    resposta = cliente.post(f"/usuarios/{alvo.id}/senha", json={"senha_nova": "primeira-senha-77"})
    assert resposta.status_code == 403


# --------------------------------------------------------------- lista da equipe


def test_qualquer_pessoa_liberada_ve_a_equipe_para_abrir_conversa(cliente, escola, banco):
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    criar_usuario(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)

    resposta = cliente.get("/usuarios/equipe")
    assert resposta.status_code == 200
    emails = [pessoa["email"] for pessoa in resposta.json()]
    assert "direcao@exemplo.test" in emails
    # A lista não entrega data de último acesso nem se a pessoa tem senha.
    assert "ultimo_acesso_em" not in resposta.json()[0]
    assert "tem_senha" not in resposta.json()[0]


def test_quem_esta_pendente_nao_ve_a_equipe(cliente, escola, banco):
    com_senha(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
    cliente.post("/auth/entrar", json={"email": "novo@exemplo.test", "senha": SENHA})
    assert cliente.get("/usuarios/equipe").status_code == 403
