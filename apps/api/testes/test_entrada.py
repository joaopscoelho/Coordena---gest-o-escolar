"""Entrada, sessao e saida (RF01 a RF03)."""

from sqlalchemy import select

from app.core.perfis import Perfil
from app.core.seguranca import CABECALHO_CSRF, COOKIE_CSRF, COOKIE_SESSAO
from app.modelos import Auditoria, Usuario
from testes.conftest import criar_usuario, entrar, token_de


def test_saude_responde_sem_sessao(cliente):
    resposta = cliente.get("/saude")
    assert resposta.status_code == 200
    assert resposta.json()["banco"] == "ok"


def test_me_sem_sessao_devolve_401(cliente):
    resposta = cliente.get("/me")
    assert resposta.status_code == 401
    assert resposta.json()["detail"]["codigo"] == "sem_sessao"


def test_dominio_de_fora_e_bloqueado(cliente, escola, banco):
    # RF01: so entram contas do dominio institucional.
    resposta = cliente.post("/auth/google", json={"credencial": token_de("alguem@gmail.com")})
    assert resposta.status_code == 403
    assert resposta.json()["detail"]["codigo"] == "dominio_nao_autorizado"
    assert banco.scalar(select(Usuario)) is None
    recusa = banco.scalar(select(Auditoria).where(Auditoria.acao == "entrada_recusada"))
    assert recusa is not None


def test_token_invalido_devolve_401(cliente, escola):
    resposta = cliente.post("/auth/google", json={"credencial": "credencial-qualquer-invalida"})
    assert resposta.status_code == 401
    assert resposta.json()["detail"]["codigo"] == "token_invalido"


def test_primeiro_acesso_cria_usuario_pendente(cliente, escola, banco):
    # RF02: quem chega fica pendente ate a direcao aprovar.
    dados = entrar(cliente, "professora.nova@exemplo.test")
    assert dados["perfil"] == Perfil.PENDENTE
    assert dados["capacidades"] == []
    assert dados["escola"]["nome"] == "Escola Estadual Ficticia"
    assert cliente.cookies.get(COOKIE_SESSAO)
    assert cliente.cookies.get(COOKIE_CSRF)

    usuario = banco.scalar(select(Usuario).where(Usuario.email == "professora.nova@exemplo.test"))
    assert usuario.perfil == Perfil.PENDENTE
    assert usuario.aprovado_em is None


def test_email_da_lista_da_direcao_entra_aprovado(cliente, escola):
    dados = entrar(cliente, "direcao@exemplo.test")
    assert dados["perfil"] == Perfil.DIRECAO
    assert "usuarios.aprovar" in dados["capacidades"]


def test_usuario_pendente_nao_acessa_turmas(cliente, escola):
    entrar(cliente, "pendente@exemplo.test")
    resposta = cliente.get("/turmas")
    assert resposta.status_code == 403
    assert resposta.json()["detail"]["codigo"] == "perfil_pendente"


def test_segunda_entrada_reaproveita_o_mesmo_usuario(cliente, escola, banco):
    entrar(cliente, "direcao@exemplo.test")
    cliente.cookies.clear()
    entrar(cliente, "direcao@exemplo.test")
    assert len(list(banco.scalars(select(Usuario)))) == 1


def test_usuario_desativado_nao_entra(cliente, escola, banco):
    usuario = criar_usuario(banco, escola, "saiu@exemplo.test", Perfil.PROFESSOR)
    usuario.ativo = False
    banco.commit()
    resposta = cliente.post("/auth/google", json={"credencial": token_de("saiu@exemplo.test")})
    assert resposta.status_code == 403
    assert resposta.json()["detail"]["codigo"] == "usuario_inativo"


def test_sair_limpa_a_sessao(cliente, escola):
    entrar(cliente, "direcao@exemplo.test")
    assert cliente.post("/auth/sair").status_code == 200
    assert cliente.get("/me").status_code == 401


def test_sair_sem_csrf_e_recusado(cliente, escola):
    entrar(cliente, "direcao@exemplo.test")
    del cliente.headers[CABECALHO_CSRF]
    resposta = cliente.post("/auth/sair")
    assert resposta.status_code == 403
    assert resposta.json()["detail"]["codigo"] == "csrf_invalido"


def test_sair_de_todos_derruba_as_sessoes_antigas(cliente, escola, banco):
    # RF03: o token antigo deixa de valer em qualquer aparelho.
    entrar(cliente, "direcao@exemplo.test")
    cookie_antigo = cliente.cookies.get(COOKIE_SESSAO)
    csrf_antigo = cliente.cookies.get(COOKIE_CSRF)

    assert cliente.post("/auth/sair-todos").status_code == 200

    cliente.cookies.set(COOKIE_SESSAO, cookie_antigo)
    cliente.cookies.set(COOKIE_CSRF, csrf_antigo)
    resposta = cliente.get("/me")
    assert resposta.status_code == 401
    assert resposta.json()["detail"]["codigo"] == "sessao_encerrada"


def test_entrada_registra_auditoria(cliente, escola, banco):
    entrar(cliente, "direcao@exemplo.test")
    acoes = {linha.acao for linha in banco.scalars(select(Auditoria))}
    assert "primeiro_acesso" in acoes
