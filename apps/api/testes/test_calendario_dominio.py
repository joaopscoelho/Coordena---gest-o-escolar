"""Contagem de dias letivos (RN08, RF25, RF22)."""

from datetime import date

import pytest

from app.dominio.calendario import (
    ContagemDoAno,
    FaixaDeDias,
    ano_fecha_o_minimo,
    contagem_do_ano,
    contar_dias_letivos,
    e_dia_letivo,
    faltam_para_o_minimo,
    periodos_se_sobrepoem,
)

# Calendário 2026 da rede (RN09): 4/2 a 18/12, recessos em julho e outubro.
INICIO = date(2026, 2, 4)
FIM = date(2026, 12, 18)
RECESSOS = [
    FaixaDeDias(date(2026, 7, 20), date(2026, 7, 31)),
    FaixaDeDias(date(2026, 10, 13), date(2026, 10, 16)),
]


class TestDiaLetivo:
    def test_dia_de_semana_comum_conta(self):
        assert e_dia_letivo(date(2026, 3, 11), []) is True  # quarta

    @pytest.mark.parametrize("dia", [date(2026, 3, 14), date(2026, 3, 15)])
    def test_fim_de_semana_nao_conta(self, dia):
        assert e_dia_letivo(dia, []) is False

    def test_feriado_no_meio_da_semana_nao_conta(self):
        feriado = [FaixaDeDias(date(2026, 4, 21), date(2026, 4, 21))]
        assert e_dia_letivo(date(2026, 4, 21), feriado) is False

    def test_sabado_letivo_conta(self):
        sabado = [FaixaDeDias(date(2026, 3, 14), date(2026, 3, 14), letivo=True)]
        assert e_dia_letivo(date(2026, 3, 14), sabado) is True

    def test_sabado_letivo_ganha_de_um_recesso_no_mesmo_dia(self):
        faixas = [
            FaixaDeDias(date(2026, 3, 9), date(2026, 3, 20)),
            FaixaDeDias(date(2026, 3, 14), date(2026, 3, 14), letivo=True),
        ]
        assert e_dia_letivo(date(2026, 3, 14), faixas) is True


class TestContagem:
    def test_uma_semana_cheia_tem_cinco_dias(self):
        assert contar_dias_letivos(date(2026, 3, 9), date(2026, 3, 15)) == 5

    def test_fim_antes_do_inicio_nao_conta(self):
        assert contar_dias_letivos(date(2026, 3, 15), date(2026, 3, 9)) == 0

    def test_mesmo_dia_util_conta_um(self):
        assert contar_dias_letivos(date(2026, 3, 11), date(2026, 3, 11)) == 1

    def test_recesso_tira_os_dias_uteis(self):
        sem_recesso = contar_dias_letivos(date(2026, 7, 1), date(2026, 7, 31))
        com_recesso = contar_dias_letivos(date(2026, 7, 1), date(2026, 7, 31), RECESSOS)
        assert sem_recesso - com_recesso == 10  # 20 a 31 de julho, dias úteis

    def test_ano_letivo_de_2026_nao_fecha_os_200_dias_so_com_os_recessos(self):
        """Sem sábados letivos e sem contar feriados, o ano fica perto do limite."""
        total = contar_dias_letivos(INICIO, FIM, RECESSOS)
        assert 200 <= total <= 215

    def test_sabados_letivos_somam(self):
        sabados = [
            FaixaDeDias(date(2026, 3, 14), date(2026, 3, 14), letivo=True),
            FaixaDeDias(date(2026, 5, 9), date(2026, 5, 9), letivo=True),
        ]
        base = contar_dias_letivos(INICIO, FIM, RECESSOS)
        com_sabados = contar_dias_letivos(INICIO, FIM, [*RECESSOS, *sabados])
        assert com_sabados == base + 2


class TestMinimoLegal:
    def test_duzentos_dias_fecha(self):
        assert ano_fecha_o_minimo(200) is True
        assert faltam_para_o_minimo(200) == 0

    def test_abaixo_de_duzentos_avisa_quantos_faltam(self):
        assert ano_fecha_o_minimo(196) is False
        assert faltam_para_o_minimo(196) == 4


class TestContagemDoAno:
    def test_no_meio_do_ano(self):
        contagem = contagem_do_ano(INICIO, FIM, date(2026, 6, 30), RECESSOS)
        assert isinstance(contagem, ContagemDoAno)
        assert contagem.ate_hoje > 0
        assert contagem.restantes > 0
        assert contagem.ate_hoje + contagem.restantes == contagem.total

    def test_antes_do_comeco_das_aulas(self):
        contagem = contagem_do_ano(INICIO, FIM, date(2026, 1, 15), RECESSOS)
        assert contagem.ate_hoje == 0
        assert contagem.restantes == contagem.total

    def test_depois_do_fim_do_ano(self):
        contagem = contagem_do_ano(INICIO, FIM, date(2026, 12, 31), RECESSOS)
        assert contagem.ate_hoje == contagem.total
        assert contagem.restantes == 0


class TestSobreposicao:
    def test_periodos_que_se_cruzam(self):
        assert periodos_se_sobrepoem(
            date(2026, 3, 1), date(2026, 3, 10), date(2026, 3, 8), date(2026, 3, 15)
        )

    def test_periodos_que_se_encostam_no_mesmo_dia(self):
        assert periodos_se_sobrepoem(
            date(2026, 3, 1), date(2026, 3, 10), date(2026, 3, 10), date(2026, 3, 15)
        )

    def test_periodos_separados(self):
        assert not periodos_se_sobrepoem(
            date(2026, 3, 1), date(2026, 3, 10), date(2026, 3, 11), date(2026, 3, 15)
        )
