"""Alunos: cadastro, busca e o limite de visao do professor (RF14, RF18)."""

from sqlalchemy import select

from app.core.perfis import Perfil
from app.modelos import Aluno, Auditoria
from testes.conftest import criar_usuario, entrar


def criar_alunos(cliente, turmas):
    cliente.post(
        "/alunos",
        json={
            "matricula": "20260001",
            "nome": "Ana Ficticia",
            "turma_id": turmas[0].id,
            "participa_pe_de_meia": True,
        },
    )
    cliente.post(
        "/alunos",
        json={"matricula": "20260002", "nome": "Bruno Exemplo", "turma_id": turmas[1].id},
    )


def test_secretaria_cadastra_aluno(cliente, escola, banco, turmas):
    criar_usuario(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA)
    entrar(cliente, "secretaria@exemplo.test")
    resposta = cliente.post(
        "/alunos",
        json={"matricula": "20260001", "nome": "Ana Ficticia", "turma_id": turmas[0].id},
    )
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["turma"]["nome_exibicao"] == "1º EM 5"
    assert banco.scalar(select(Aluno).where(Aluno.matricula == "20260001")) is not None


def test_matricula_repetida_devolve_conflito(cliente, escola, turmas):
    entrar(cliente, "direcao@exemplo.test")
    cliente.post("/alunos", json={"matricula": "20260001", "nome": "Ana Ficticia"})
    resposta = cliente.post("/alunos", json={"matricula": "20260001", "nome": "Outra Pessoa"})
    assert resposta.status_code == 409


def test_professor_nao_cadastra_aluno(cliente, escola, banco, turmas):
    criar_usuario(banco, escola, "prof@exemplo.test", Perfil.PROFESSOR, [turmas[0]])
    entrar(cliente, "prof@exemplo.test")
    resposta = cliente.post("/alunos", json={"matricula": "20260003", "nome": "Nao Vai"})
    assert resposta.status_code == 403


def test_professor_so_ve_alunos_das_suas_turmas(cliente, escola, banco, turmas):
    # RF18
    entrar(cliente, "direcao@exemplo.test")
    criar_alunos(cliente, turmas)
    cliente.cookies.clear()

    criar_usuario(banco, escola, "prof@exemplo.test", Perfil.PROFESSOR, [turmas[0]])
    entrar(cliente, "prof@exemplo.test")
    resposta = cliente.get("/alunos")
    assert [item["nome"] for item in resposta.json()] == ["Ana Ficticia"]

    fora = cliente.get(f"/alunos?turma={turmas[1].id}")
    assert fora.status_code == 403
    assert fora.json()["detail"]["codigo"] == "turma_fora_do_seu_acesso"


def test_busca_por_nome_e_por_matricula(cliente, escola, turmas):
    entrar(cliente, "direcao@exemplo.test")
    criar_alunos(cliente, turmas)
    assert len(cliente.get("/alunos?q=Bruno").json()) == 1
    assert len(cliente.get("/alunos?q=20260001").json()) == 1
    assert len(cliente.get("/alunos?q=ninguem").json()) == 0


def test_ver_ficha_do_aluno_fica_na_auditoria(cliente, escola, banco, turmas):
    # LGPD: leitura de dado de menor e registrada.
    entrar(cliente, "direcao@exemplo.test")
    criado = cliente.post("/alunos", json={"matricula": "20260001", "nome": "Ana Ficticia"}).json()
    assert cliente.get(f"/alunos/{criado['id']}").status_code == 200
    registro = banco.scalar(select(Auditoria).where(Auditoria.acao == "aluno_consultado"))
    assert registro is not None
    assert registro.entidade_id == str(criado["id"])


def test_professor_sem_turma_nao_ve_aluno_nenhum(cliente, escola, banco, turmas):
    entrar(cliente, "direcao@exemplo.test")
    criar_alunos(cliente, turmas)
    cliente.cookies.clear()
    criar_usuario(banco, escola, "sem.turma@exemplo.test", Perfil.PROFESSOR)
    entrar(cliente, "sem.turma@exemplo.test")
    assert cliente.get("/alunos").json() == []
