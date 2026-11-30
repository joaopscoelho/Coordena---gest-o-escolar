"""Arquivos da escola: o que cada perfil enxerga, e o pedido de acesso.

O ponto desta aba é não decidir permissão por conta própria: ela lê o
compartilhamento da pasta e mostra o que ele já permite. Os testes cuidam
justamente disso — que ninguém veja o que não lhe foi compartilhado, e que o
dado de saúde de menor fique fora do alcance de quem não precisa dele.
"""

import pytest

from app.core.limite_taxa import limite_entrada
from app.core.perfis import Perfil
from app.modelos.arquivo import (
    AlvoDaPermissao,
    Arquivo,
    PapelNoArquivo,
    PermissaoDeArquivo,
    TipoDeArquivo,
)
from app.servicos import arquivos as servico
from testes.conftest import criar_usuario, entrar_com_senha
from app.core import senha as cofre

SENHA = "horta-da-escola-2026"


@pytest.fixture(autouse=True)
def limpar_limite():
    limite_entrada.limpar()
    yield
    limite_entrada.limpar()


def com_senha(banco, escola, email, perfil):
    usuario = criar_usuario(banco, escola, email, perfil)
    usuario.senha_hash = cofre.criar_hash(SENHA)
    banco.commit()
    return usuario


def pasta(banco, escola, nome, dentro=None, herda=True):
    item = Arquivo(
        escola_id=escola.id,
        pasta_id=dentro.id if dentro else None,
        nome=nome,
        tipo=TipoDeArquivo.PASTA,
        herda_permissao=herda,
    )
    banco.add(item)
    banco.commit()
    return item


def arquivo(banco, escola, nome, dentro):
    item = Arquivo(
        escola_id=escola.id, pasta_id=dentro.id, nome=nome, tipo=TipoDeArquivo.PDF
    )
    banco.add(item)
    banco.commit()
    return item


def compartilhar(banco, item, *, pessoa=None, perfil=None, equipe=False, turma=None, papel=PapelNoArquivo.LEITOR):
    if equipe:
        alvo, extra = AlvoDaPermissao.EQUIPE, {}
    elif pessoa is not None:
        alvo, extra = AlvoDaPermissao.PESSOA, {"pessoa_id": pessoa.id}
    elif perfil is not None:
        alvo, extra = AlvoDaPermissao.PERFIL, {"perfil": str(perfil)}
    else:
        alvo, extra = AlvoDaPermissao.TURMA, {"turma_id": turma.id}
    banco.add(PermissaoDeArquivo(arquivo_id=item.id, alvo=alvo, papel=papel, **extra))
    banco.commit()


# --------------------------------------------------------------- quem alcança o quê


def test_sem_compartilhamento_ninguem_alcanca(banco, escola):
    professor = com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    secreta = pasta(banco, escola, "01 Direção", raiz)

    assert servico.papel_de(banco, secreta, professor) is None
    assert servico.enxerga(banco, secreta, professor) is False


def test_a_permissao_desce_da_pasta(banco, escola):
    professor = com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    pedagogico = pasta(banco, escola, "03 Pedagógico", raiz)
    dentro = arquivo(banco, escola, "Plano.pdf", pedagogico)
    compartilhar(banco, pedagogico, perfil=Perfil.PROFESSOR)

    assert servico.papel_de(banco, dentro, professor) == PapelNoArquivo.LEITOR


def test_editor_vence_leitor(banco, escola):
    pessoa = com_senha(banco, escola, "direcao@exemplo.test", Perfil.DIRECAO)
    raiz = pasta(banco, escola, "Drive")
    item = pasta(banco, escola, "05 Comunicados", raiz)
    compartilhar(banco, item, equipe=True, papel=PapelNoArquivo.LEITOR)
    compartilhar(banco, item, pessoa=pessoa, papel=PapelNoArquivo.EDITOR)

    assert servico.papel_de(banco, item, pessoa) == PapelNoArquivo.EDITOR


def test_pasta_que_nao_herda_fica_restrita(banco, escola):
    """O caso dos atestados: a equipe lê a pasta de cima, mas não esta."""
    professor = com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    secretaria = com_senha(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA)
    raiz = pasta(banco, escola, "Drive")
    sec = pasta(banco, escola, "02 Secretaria", raiz)
    compartilhar(banco, sec, equipe=True)
    atestados = pasta(banco, escola, "Atestados", sec, herda=False)
    compartilhar(banco, atestados, pessoa=secretaria, papel=PapelNoArquivo.EDITOR)

    assert servico.papel_de(banco, sec, professor) == PapelNoArquivo.LEITOR
    assert servico.papel_de(banco, atestados, professor) is None
    assert servico.papel_de(banco, atestados, secretaria) == PapelNoArquivo.EDITOR


def test_a_pasta_aparece_quando_a_pessoa_alcanca_algo_dentro(banco, escola):
    professor = com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    turmas = pasta(banco, escola, "04 Turmas", raiz)
    minha = pasta(banco, escola, "1º A", turmas)
    compartilhar(banco, minha, pessoa=professor, papel=PapelNoArquivo.EDITOR)

    assert servico.papel_de(banco, turmas, professor) is None
    assert servico.enxerga(banco, turmas, professor) is True


# --------------------------------------------------------------- a listagem


def test_a_listagem_esconde_o_que_a_pessoa_nao_alcanca(cliente, banco, escola):
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    pasta(banco, escola, "01 Direção", raiz)
    aberta = pasta(banco, escola, "05 Comunicados", raiz)
    compartilhar(banco, aberta, equipe=True)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    corpo = cliente.get("/arquivos").json()
    nomes = [item["nome"] for item in corpo["itens"]]
    assert nomes == ["05 Comunicados"]


def test_dentro_de_uma_pasta_que_a_pessoa_le_o_restrito_aparece_com_cadeado(
    cliente, banco, escola
):
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    secretaria = com_senha(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA)
    raiz = pasta(banco, escola, "Drive")
    sec = pasta(banco, escola, "02 Secretaria", raiz)
    compartilhar(banco, sec, equipe=True)
    atestados = pasta(banco, escola, "Atestados", sec, herda=False)
    compartilhar(banco, atestados, pessoa=secretaria, papel=PapelNoArquivo.EDITOR)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    corpo = cliente.get(f"/arquivos?pasta={sec.id}").json()
    linha = next(item for item in corpo["itens"] if item["nome"] == "Atestados")
    assert linha["papel"] is None
    assert linha["itens"] is None


def test_nao_abre_pasta_que_a_pessoa_nao_alcanca(cliente, banco, escola):
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    fechada = pasta(banco, escola, "01 Direção", raiz)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    assert cliente.get(f"/arquivos?pasta={fechada.id}").status_code == 404


def test_quem_esta_pendente_nao_ve_arquivo_nenhum(cliente, banco, escola):
    com_senha(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
    raiz = pasta(banco, escola, "Drive")
    compartilhar(banco, raiz, equipe=True)

    entrar_com_senha(cliente, "novo@exemplo.test", SENHA)
    assert cliente.get("/arquivos").status_code == 403


# --------------------------------------------------------------- pedido de acesso


def test_o_ciclo_do_pedido_de_acesso(cliente, banco, escola):
    professor = com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    secretaria = com_senha(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA)
    raiz = pasta(banco, escola, "Drive")
    sec = pasta(banco, escola, "02 Secretaria", raiz)
    compartilhar(banco, sec, equipe=True)
    atestados = pasta(banco, escola, "Atestados", sec, herda=False)
    compartilhar(banco, atestados, pessoa=secretaria, papel=PapelNoArquivo.EDITOR)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    pedido = cliente.post(f"/arquivos/{atestados.id}/pedido-de-acesso", json={})
    assert pedido.status_code == 200
    assert "Dora" in pedido.json()["mensagem"] or secretaria.nome in pedido.json()["mensagem"]

    cliente.post("/auth/sair")
    limite_entrada.limpar()
    entrar_com_senha(cliente, "secretaria@exemplo.test", SENHA)
    abertos = cliente.get("/arquivos/pedidos").json()
    assert len(abertos) == 1
    assert abertos[0]["solicitante"]["nome"] == professor.nome

    liberado = cliente.post(f"/arquivos/pedidos/{abertos[0]['id']}/liberar", json={})
    assert liberado.status_code == 200

    banco.expire_all()
    assert servico.papel_de(banco, atestados, professor) == PapelNoArquivo.LEITOR


def test_nao_pede_acesso_ao_que_ja_abre(cliente, banco, escola):
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    aberta = pasta(banco, escola, "05 Comunicados", raiz)
    compartilhar(banco, aberta, equipe=True)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    resposta = cliente.post(f"/arquivos/{aberta.id}/pedido-de-acesso", json={})
    assert resposta.status_code == 400
    assert resposta.json()["detail"]["codigo"] == "ja_tem_acesso"


def test_pedir_duas_vezes_nao_duplica(cliente, banco, escola):
    secretaria = com_senha(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA)
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    sec = pasta(banco, escola, "02 Secretaria", raiz)
    compartilhar(banco, sec, equipe=True)
    restrita = pasta(banco, escola, "Atestados", sec, herda=False)
    compartilhar(banco, restrita, pessoa=secretaria, papel=PapelNoArquivo.EDITOR)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    cliente.post(f"/arquivos/{restrita.id}/pedido-de-acesso", json={})
    cliente.post(f"/arquivos/{restrita.id}/pedido-de-acesso", json={})

    cliente.post("/auth/sair")
    limite_entrada.limpar()
    entrar_com_senha(cliente, "secretaria@exemplo.test", SENHA)
    assert len(cliente.get("/arquivos/pedidos").json()) == 1


def test_quem_nao_cuida_da_pasta_nao_libera(cliente, banco, escola):
    secretaria = com_senha(banco, escola, "secretaria@exemplo.test", Perfil.SECRETARIA)
    com_senha(banco, escola, "professor@exemplo.test", Perfil.PROFESSOR)
    outro = com_senha(banco, escola, "outro@exemplo.test", Perfil.PROFESSOR)
    raiz = pasta(banco, escola, "Drive")
    sec = pasta(banco, escola, "02 Secretaria", raiz)
    compartilhar(banco, sec, equipe=True)
    restrita = pasta(banco, escola, "Atestados", sec, herda=False)
    compartilhar(banco, restrita, pessoa=secretaria, papel=PapelNoArquivo.EDITOR)

    entrar_com_senha(cliente, "professor@exemplo.test", SENHA)
    cliente.post(f"/arquivos/{restrita.id}/pedido-de-acesso", json={})
    cliente.post("/auth/sair")
    limite_entrada.limpar()

    entrar_com_senha(cliente, "outro@exemplo.test", SENHA)
    assert cliente.get("/arquivos/pedidos").json() == []
    assert cliente.post("/arquivos/pedidos/1/liberar", json={}).status_code == 403
