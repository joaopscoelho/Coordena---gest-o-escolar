"""Regras de negocio da secao 6 do escopo. E a parte do sistema que vem da lei."""

import pytest

from app.dominio.frequencia import (
    BASE_LEGAL,
    DIAS_LETIVOS_MINIMOS_ANO,
    SituacaoPeDeMeia,
    TipoAusenciaLegal,
    abre_busca_ativa,
    alerta_conselho_tutelar,
    alerta_de_media,
    ano_letivo_valido,
    avaliar_aluno,
    estimar_dias_letivos,
    limite_faltas_conselho_tutelar,
    percentual_presenca,
    risco_reprovacao_por_falta,
    situacao_pe_de_meia,
)


class TestRN01RiscoDeReprovacao:
    def test_exatamente_75_por_cento_nao_reprova(self):
        # LDB, art. 24, VI: a exigencia e de 75% de frequencia.
        percentual = percentual_presenca(dias_letivos=200, faltas=50)
        assert percentual == 0.75
        assert risco_reprovacao_por_falta(percentual) is False

    def test_abaixo_de_75_por_cento_entra_em_risco(self):
        percentual = percentual_presenca(dias_letivos=200, faltas=51)
        assert risco_reprovacao_por_falta(percentual) is True

    def test_sem_dias_letivos_nao_divide_por_zero(self):
        assert percentual_presenca(dias_letivos=0, faltas=10) == 0.0

    def test_mais_faltas_que_dias_nao_gera_presenca_negativa(self):
        assert percentual_presenca(dias_letivos=10, faltas=30) == 0.0


class TestRN02ConselhoTutelar:
    def test_limite_e_sete_e_meio_por_cento_dos_dias_letivos(self):
        assert limite_faltas_conselho_tutelar(200) == pytest.approx(15.0)

    def test_quinze_faltas_em_duzentos_dias_ainda_nao_avisa(self):
        assert alerta_conselho_tutelar(dias_letivos=200, faltas=15) is False

    def test_dezesseis_faltas_em_duzentos_dias_avisa(self):
        assert alerta_conselho_tutelar(dias_letivos=200, faltas=16) is True

    def test_falta_justificada_continua_contando(self):
        # RN06: o atestado justifica, mas a falta nao desaparece da frequencia.
        assert alerta_conselho_tutelar(dias_letivos=100, faltas=20) is True


class TestRN03BuscaAtiva:
    def test_cinco_dias_seguidos_abre_busca_ativa(self):
        assert abre_busca_ativa(5) is True

    def test_quatro_dias_seguidos_ainda_nao(self):
        assert abre_busca_ativa(4) is False

    def test_escola_pode_mudar_o_limite(self):
        # RN10: o limite fica em configuracao por escola.
        assert abre_busca_ativa(3, limite=3) is True
        assert abre_busca_ativa(3, limite=7) is False


class TestRN04PeDeMeia:
    def test_oitenta_por_cento_no_mes_fica_regular(self):
        assert situacao_pe_de_meia(0.80) is SituacaoPeDeMeia.REGULAR

    def test_abaixo_de_oitenta_no_mes_bloqueia_a_parcela(self):
        assert situacao_pe_de_meia(0.70, 0.70) is SituacaoPeDeMeia.PARCELA_BLOQUEADA

    def test_media_do_ano_em_oitenta_libera_a_parcela(self):
        assert situacao_pe_de_meia(0.70, 0.82) is SituacaoPeDeMeia.PARCELA_LIBERADA_PELA_MEDIA


class TestRN05MediaParcial:
    def test_abaixo_de_sessenta_alerta(self):
        assert alerta_de_media(59.9) is True

    def test_sessenta_nao_alerta(self):
        assert alerta_de_media(60.0) is False

    def test_sem_media_lancada_nao_alerta(self):
        assert alerta_de_media(None) is False


class TestRN07AusenciasQueSaemDaConta:
    def test_toda_hipotese_legal_tem_base_citada(self):
        for tipo in TipoAusenciaLegal:
            assert BASE_LEGAL[tipo]

    def test_atestado_medico_comum_nao_e_hipotese_legal(self):
        # RN06: nao existe abono geral de faltas.
        assert "atestado" not in {str(tipo) for tipo in TipoAusenciaLegal}


class TestRN08DiasLetivos:
    def test_duzentos_dias_e_o_minimo(self):
        assert DIAS_LETIVOS_MINIMOS_ANO == 200
        assert ano_letivo_valido(200) is True
        assert ano_letivo_valido(199) is False


class TestRF32EstimarDiasLetivos:
    def test_estima_o_periodo_da_planilha_de_busca_ativa(self):
        # Planilha "BA": 9 faltas com 70% de presenca equivale a 30 dias letivos.
        assert estimar_dias_letivos(faltas=9, percentual_presenca_informado=0.70) == 30

    def test_sem_faltas_nao_da_para_inferir(self):
        assert estimar_dias_letivos(faltas=0, percentual_presenca_informado=0.9) is None

    def test_presenca_de_cem_por_cento_nao_da_para_inferir(self):
        assert estimar_dias_letivos(faltas=5, percentual_presenca_informado=1.0) is None


class TestAvaliacaoCompleta:
    def test_aluno_em_situacao_regular_nao_tem_alerta(self):
        situacao = avaliar_aluno(
            dias_letivos=100,
            faltas=5,
            faltas_seguidas=1,
            dias_letivos_no_mes=20,
            faltas_no_mes=2,
            media_parcial=75.0,
            participa_pe_de_meia=True,
        )
        assert situacao.tem_alerta is False
        assert situacao.pe_de_meia is SituacaoPeDeMeia.REGULAR

    def test_aluno_com_muitas_faltas_acumula_alertas(self):
        situacao = avaliar_aluno(
            dias_letivos=100,
            faltas=40,
            faltas_seguidas=6,
            faltas_justificadas=3,
            dias_letivos_no_mes=20,
            faltas_no_mes=10,
            media_parcial=45.0,
            participa_pe_de_meia=True,
        )
        assert situacao.risco_reprovacao is True
        assert situacao.alerta_conselho_tutelar is True
        assert situacao.busca_ativa is True
        assert situacao.alerta_media is True
        assert situacao.pe_de_meia is SituacaoPeDeMeia.PARCELA_BLOQUEADA
        assert situacao.faltas_justificadas == 3
        assert situacao.tem_alerta is True

    def test_pe_de_meia_fica_de_fora_de_quem_nao_participa(self):
        situacao = avaliar_aluno(dias_letivos=100, faltas=1, participa_pe_de_meia=False)
        assert situacao.pe_de_meia is None
