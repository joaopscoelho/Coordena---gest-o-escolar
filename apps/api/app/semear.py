"""Dados ficticios para desenvolvimento.

LGPD: nenhum dado real de aluno ou de servidor entra no repositorio, nos testes
ou em ambiente de demonstracao (escopo, secao 10). Tudo aqui e inventado.

    python -m app.semear
"""

import random
import sys

from sqlalchemy import select

from app.core.perfis import Perfil
from app.db.base import Base
from app.db.sessao import obter_engine, obter_fabrica
from app.modelos import Aluno, Escola, Turma, Usuario, UsuarioTurma
from app.servicos.turma_codigo import ler_codigo_de_turma

CODIGOS_DE_TURMA = [
    "1º EM REG 5 - 2079510",
    "2º EM REG 1 - 2079511",
    "9º EF AF REG 1 - 2084339",
]

EQUIPE = [
    ("direcao@exemplo.test", "Marina Fictícia da Silva", Perfil.DIRECAO),
    ("especialista@exemplo.test", "Rui Imaginário Costa", Perfil.ESPECIALISTA),
    ("secretaria@exemplo.test", "Dora Fantasia Lopes", Perfil.SECRETARIA),
    ("professor1@exemplo.test", "Paulo Inventado Rocha", Perfil.PROFESSOR),
    ("professor2@exemplo.test", "Lia Suposta Andrade", Perfil.PROFESSOR),
    ("pendente@exemplo.test", "Quem Acabou de Entrar", Perfil.PENDENTE),
]

NOMES = [
    "Ana",
    "Bruno",
    "Clara",
    "Davi",
    "Elisa",
    "Felipe",
    "Gabi",
    "Heitor",
    "Isis",
    "João",
    "Kelly",
    "Lucas",
    "Maya",
    "Nina",
    "Otávio",
    "Pedro",
    "Rafa",
    "Sofia",
    "Téo",
    "Vitória",
]
SOBRENOMES = ["Teste", "Exemplo", "Fictício", "Amostra", "Modelo", "Rascunho"]


def semear() -> None:
    Base.metadata.create_all(obter_engine())
    sessao = obter_fabrica()()
    aleatorio = random.Random(2026)

    escola = sessao.scalar(select(Escola).limit(1))
    if escola is None:
        escola = Escola(
            nome="Escola Estadual Fictícia de Minas",
            codigo_inep="31000000",
            dominio_google="exemplo.test",
            config_json={"dias_busca_ativa": 5, "media_minima": 60},
        )
        sessao.add(escola)
        sessao.flush()

    turmas: list[Turma] = []
    for codigo in CODIGOS_DE_TURMA:
        lido = ler_codigo_de_turma(codigo)
        turma = sessao.scalar(
            select(Turma).where(
                Turma.escola_id == escola.id, Turma.codigo_externo == lido.codigo_externo
            )
        )
        if turma is None:
            turma = Turma(
                escola_id=escola.id,
                codigo_externo=lido.codigo_externo,
                serie=lido.serie,
                etapa=lido.etapa,
                numero=lido.numero,
                nome_exibicao=lido.nome_exibicao,
                ano_letivo=2026,
            )
            sessao.add(turma)
            sessao.flush()
        turmas.append(turma)

    for email, nome, perfil in EQUIPE:
        usuario = sessao.scalar(select(Usuario).where(Usuario.email == email))
        if usuario is None:
            usuario = Usuario(
                escola_id=escola.id,
                email=email,
                nome=nome,
                perfil=perfil,
                google_sub=f"ficticio-{email}",
            )
            sessao.add(usuario)
            sessao.flush()
        if perfil == Perfil.PROFESSOR and not usuario.atribuicoes:
            sessao.add(
                UsuarioTurma(
                    usuario_id=usuario.id,
                    turma_id=aleatorio.choice(turmas).id,
                    disciplina="Matemática",
                )
            )

    matricula = 20260001
    for turma in turmas:
        existentes = sessao.scalars(select(Aluno).where(Aluno.turma_id == turma.id)).all()
        if existentes:
            continue
        for _ in range(12):
            sessao.add(
                Aluno(
                    escola_id=escola.id,
                    matricula=str(matricula),
                    nome=f"{aleatorio.choice(NOMES)} {aleatorio.choice(SOBRENOMES)}",
                    turma_id=turma.id,
                    participa_pe_de_meia=aleatorio.random() < 0.6,
                )
            )
            matricula += 1

    sessao.commit()
    total = sessao.scalar(select(Aluno).where(Aluno.escola_id == escola.id))
    sessao.close()
    print("Dados ficticios criados.", file=sys.stderr)
    print(f"Escola: {escola.nome}", file=sys.stderr)
    print(f"Turmas: {', '.join(t.nome_exibicao for t in turmas)}", file=sys.stderr)
    print(
        f"Equipe: {len(EQUIPE)} usuarios; alunos de exemplo criados: {bool(total)}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    semear()
