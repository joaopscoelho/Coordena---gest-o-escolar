"""Turmas, incluindo o cadastro a partir do codigo da planilha."""

from app.core.perfis import Perfil
from testes.conftest import criar_usuario, entrar


def test_cadastrar_turma_pelo_codigo_da_planilha(cliente, escola, banco):
    entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.post("/turmas", json={"codigo_turma": "1º EM REG 5 - 2079510"})
    assert resposta.status_code == 201, resposta.text
    dados = resposta.json()
    assert dados["codigo_externo"] == "2079510"
    assert dados["nome_exibicao"] == "1º EM 5"
    assert dados["serie"] == "1º"
    assert dados["etapa"] == "EM"


def test_codigo_que_nao_da_para_ler_devolve_mensagem_clara(cliente, escola):
    entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.post("/turmas", json={"codigo_turma": "turma da tarde"})
    assert resposta.status_code == 422
    detalhe = resposta.json()["detail"]
    assert detalhe["codigo"] == "codigo_de_turma_invalido"
    assert "1º EM REG 5 - 2079510" in detalhe["mensagem"]


def test_turma_repetida_devolve_conflito(cliente, escola, turmas):
    entrar(cliente, "direcao@exemplo.test")
    resposta = cliente.post("/turmas", json={"codigo_turma": "1º EM REG 5 - 2079510"})
    assert resposta.status_code == 409
    assert resposta.json()["detail"]["turma_id"] == turmas[0].id


def test_professor_nao_cadastra_turma(cliente, escola, banco, turmas):
    criar_usuario(banco, escola, "prof@exemplo.test", Perfil.PROFESSOR, [turmas[0]])
    entrar(cliente, "prof@exemplo.test")
    resposta = cliente.post("/turmas", json={"codigo_turma": "2º EM REG 1 - 2079511"})
    assert resposta.status_code == 403


def test_professor_ve_somente_as_suas_turmas(cliente, escola, banco, turmas):
    # RF18
    criar_usuario(banco, escola, "prof@exemplo.test", Perfil.PROFESSOR, [turmas[0]])
    entrar(cliente, "prof@exemplo.test")
    resposta = cliente.get("/turmas?ano=2026")
    assert resposta.status_code == 200
    assert [item["codigo_externo"] for item in resposta.json()] == ["2079510"]


def test_especialista_ve_todas_as_turmas(cliente, escola, banco, turmas):
    criar_usuario(banco, escola, "especialista@exemplo.test", Perfil.ESPECIALISTA)
    entrar(cliente, "especialista@exemplo.test")
    resposta = cliente.get("/turmas?ano=2026")
    assert len(resposta.json()) == 2


def test_listagem_traz_o_total_de_alunos(cliente, escola, banco, turmas):
    entrar(cliente, "direcao@exemplo.test")
    cliente.post(
        "/alunos",
        json={"matricula": "20260001", "nome": "Aluno Ficticio", "turma_id": turmas[0].id},
    )
    resposta = cliente.get("/turmas?ano=2026")
    por_codigo = {item["codigo_externo"]: item for item in resposta.json()}
    assert por_codigo["2079510"]["total_de_alunos"] == 1
    assert por_codigo["2084339"]["total_de_alunos"] == 0
