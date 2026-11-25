"""Aprovacao de usuarios pela direcao (RF02)."""

from sqlalchemy import select

from app.core.perfis import Perfil
from app.modelos import Auditoria, Usuario
from testes.conftest import criar_usuario, entrar


def test_professor_nao_lista_usuarios(cliente, escola, banco):
    criar_usuario(banco, escola, "prof@exemplo.test", Perfil.PROFESSOR)
    entrar(cliente, "prof@exemplo.test")
    resposta = cliente.get("/usuarios")
    assert resposta.status_code == 403
    assert resposta.json()["detail"]["codigo"] == "sem_permissao"


def test_direcao_ve_quem_esta_pendente(cliente, escola, banco):
    criar_usuario(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
    entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.get("/usuarios/pendentes")
    assert resposta.status_code == 200
    assert [item["email"] for item in resposta.json()] == ["novo@exemplo.test"]


def test_direcao_aprova_professor_e_atribui_turmas(cliente, escola, banco, turmas):
    novo = criar_usuario(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
    aprovador = entrar(cliente, "direcao@exemplo.test")

    resposta = cliente.patch(
        f"/usuarios/{novo.id}",
        json={
            "perfil": "professor",
            "turmas": [{"turma_id": turmas[0].id, "disciplina": "Matemática"}],
        },
    )
    assert resposta.status_code == 200, resposta.text
    dados = resposta.json()
    assert dados["perfil"] == Perfil.PROFESSOR
    assert dados["atribuicoes"][0]["turma"]["nome_exibicao"] == "1º EM 5"
    assert dados["atribuicoes"][0]["disciplina"] == "Matemática"

    banco.expire_all()
    salvo = banco.get(Usuario, novo.id)
    assert salvo.aprovado_por_id == aprovador["id"]
    assert salvo.aprovado_em is not None
    assert banco.scalar(select(Auditoria).where(Auditoria.acao == "usuario_atualizado")) is not None


def test_nao_da_para_atribuir_perfil_pendente(cliente, escola, banco):
    novo = criar_usuario(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
    entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.patch(f"/usuarios/{novo.id}", json={"perfil": "pendente"})
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codigo"] == "perfil_invalido"


def test_turma_inexistente_e_recusada(cliente, escola, banco):
    novo = criar_usuario(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
    entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.patch(
        f"/usuarios/{novo.id}", json={"perfil": "professor", "turmas": [{"turma_id": 9999}]}
    )
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codigo"] == "turma_inexistente"


def test_desativar_derruba_a_sessao_do_usuario(cliente, escola, banco, turmas):
    prof = criar_usuario(banco, escola, "prof@exemplo.test", Perfil.PROFESSOR, [turmas[0]])
    entrar(cliente, "direcao@exemplo.test")
    assert cliente.patch(f"/usuarios/{prof.id}", json={"ativo": False}).status_code == 200
    banco.expire_all()
    assert banco.get(Usuario, prof.id).sessao_versao == 2


def test_direcao_nao_desativa_a_si_mesma(cliente, escola):
    eu = entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.patch(f"/usuarios/{eu['id']}", json={"ativo": False})
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codigo"] == "nao_pode_se_desativar"
