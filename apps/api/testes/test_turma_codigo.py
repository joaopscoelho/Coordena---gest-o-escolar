"""Leitura do codigo de turma da SEE-MG (escopo, secao 7.1)."""

import pytest

from app.servicos.turma_codigo import (
    CodigoDeTurmaInvalido,
    ler_codigo_de_turma,
    tentar_ler_codigo_de_turma,
)


def test_turma_do_ensino_medio():
    turma = ler_codigo_de_turma("1º EM REG 5 - 2079510")
    assert turma.codigo_externo == "2079510"
    assert turma.serie == "1º"
    assert turma.etapa == "EM"
    assert turma.modalidade == "REG"
    assert turma.numero == 5
    assert turma.nome_exibicao == "1º EM 5"


def test_turma_dos_anos_finais_do_fundamental():
    turma = ler_codigo_de_turma("9º EF AF REG 1 - 2084339")
    assert turma.codigo_externo == "2084339"
    assert turma.etapa == "EF AF"
    assert turma.nome_exibicao == "9º EF AF 1"


@pytest.mark.parametrize(
    "texto",
    ["1 EM REG 5 - 2079510", "1o EM REG 5 - 2079510", "  1º  EM  REG  5  -  2079510  "],
)
def test_aceita_variacoes_de_digitacao(texto):
    assert ler_codigo_de_turma(texto).codigo_externo == "2079510"


@pytest.mark.parametrize("texto", ["", "1º EM REG 5", "turma do joao", "EM REG - 123"])
def test_recusa_texto_que_nao_e_turma(texto):
    with pytest.raises(CodigoDeTurmaInvalido):
        ler_codigo_de_turma(texto)


def test_versao_que_nao_levanta_erro():
    assert tentar_ler_codigo_de_turma("nada a ver") is None
