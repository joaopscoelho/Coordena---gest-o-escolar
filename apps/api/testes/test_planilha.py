"""Leitura de planilha e reconhecimento de colunas (RF28, RF29).

Os arquivos de teste imitam os formatos descritos na seção 7 do escopo. Nenhum
dado real: nomes e matrículas são inventados.
"""

import io

import pytest
from openpyxl import Workbook

from app.modelos.frequencia import TipoImportacao
from app.servicos import mapeamento
from app.servicos.planilha import PlanilhaInvalida, ler, normalizar

CABECALHO_BA = ["ID Aluno", "Estudante", "Turma", "% presença", "Faltas seguidas", "Faltas totais"]
LINHAS_BA = [
    ["20260001", "Ana Ficticia", "1º EM REG 5 - 2079510", 0.70, 5, 9],
    ["20260002", "Bruno Exemplo", "1º EM REG 5 - 2079510", 0.63, 7, 11],
    ["20260003", "Carla Amostra", "9º EF AF REG 1 - 2084339", 0.52, 12, 14],
]


def planilha_ba(com_titulo: bool = False) -> bytes:
    livro = Workbook()
    aba = livro.active
    aba.title = "Export"
    if com_titulo:
        aba.append(["Relatório de busca ativa - novembro/2026"])
        aba.append([])
    aba.append(CABECALHO_BA)
    for linha in LINHAS_BA:
        aba.append(linha)
    memoria = io.BytesIO()
    livro.save(memoria)
    return memoria.getvalue()


def planilha_completa_por_turma() -> bytes:
    """Formato 7.2: uma aba por turma."""
    livro = Workbook()
    livro.remove(livro.active)
    for turma, matriculas in (("1º EM 5", ("20260001", "20260002")), ("9º EF AF 1", ("20260003",))):
        aba = livro.create_sheet(turma)
        aba.append(["Escola Estadual Ficticia"])
        aba.append(
            [
                "Matrícula",
                "Nome",
                "Dias letivos",
                "Faltas no ano",
                "Faltas justificadas",
                "Dias letivos do mês",
                "Faltas do mês",
                "Faltas consecutivas",
                "Média parcial",
                "Pé-de-Meia",
            ]
        )
        for matricula in matriculas:
            aba.append([matricula, f"Aluno {matricula}", 180, 20, 3, 20, 2, 1, 72.5, "Sim"])
    memoria = io.BytesIO()
    livro.save(memoria)
    return memoria.getvalue()


class TestLeitura:
    def test_le_a_lista_de_busca_ativa(self):
        abas = ler(planilha_ba(), "BA.xlsm")
        assert len(abas) == 1
        aba = abas[0]
        assert aba.nome == "Export"
        assert aba.cabecalho == CABECALHO_BA
        assert len(aba.linhas) == 3
        assert aba.linhas[0]["Estudante"] == "Ana Ficticia"
        assert aba.linhas[0]["% presença"] == 0.70

    def test_pula_linhas_de_titulo_antes_do_cabecalho(self):
        aba = ler(planilha_ba(com_titulo=True), "BA.xlsx")[0]
        assert aba.cabecalho == CABECALHO_BA
        assert aba.linha_do_cabecalho == 3
        assert aba.titulos == ["Relatório de busca ativa - novembro/2026"]
        assert len(aba.linhas) == 3

    def test_le_uma_aba_por_turma(self):
        abas = ler(planilha_completa_por_turma(), "relatorio.xlsx")
        assert [aba.nome for aba in abas] == ["1º EM 5", "9º EF AF 1"]
        assert len(abas[0].linhas) == 2
        assert abas[0].linhas[0]["Dias letivos"] == 180

    def test_le_csv_com_ponto_e_virgula(self):
        conteudo = "Matrícula;Nome;Faltas\n20260001;Ana Ficticia;9\n".encode()
        aba = ler(conteudo, "frequencia.csv")[0]
        assert aba.cabecalho == ["Matrícula", "Nome", "Faltas"]
        assert aba.linhas[0]["Nome"] == "Ana Ficticia"

    def test_le_csv_em_latin1(self):
        conteudo = "Matrícula,Nome,Faltas\n20260001,João Ficticio,9\n".encode("latin-1")
        aba = ler(conteudo, "frequencia.csv")[0]
        assert aba.linhas[0]["Nome"] == "João Ficticio"

    def test_arquivo_de_outro_tipo_e_recusado(self):
        with pytest.raises(PlanilhaInvalida, match="xlsx"):
            ler(b"qualquer coisa", "foto.png")

    def test_arquivo_vazio_e_recusado(self):
        with pytest.raises(PlanilhaInvalida, match="vazio"):
            ler(b"", "planilha.xlsx")

    def test_planilha_sem_cabecalho_e_recusada(self):
        livro = Workbook()
        livro.active.append([1, 2, 3])
        livro.active.append([4, 5, 6])
        memoria = io.BytesIO()
        livro.save(memoria)
        with pytest.raises(PlanilhaInvalida, match="cabeçalho"):
            ler(memoria.getvalue(), "numeros.xlsx")

    def test_assinatura_identifica_o_formato(self):
        uma = ler(planilha_ba(), "BA.xlsm")[0].assinatura
        outra = ler(planilha_ba(com_titulo=True), "BA-de-novo.xlsx")[0].assinatura
        assert uma == outra
        assert "id aluno" in uma


class TestNormalizacao:
    @pytest.mark.parametrize(
        ("entrada", "esperado"),
        [
            ("% presença", "presenca"),
            ("Nº Faltas", "n faltas"),
            ("ID Aluno", "id aluno"),
            ("Pé-de-Meia", "pe de meia"),
            (None, ""),
        ],
    )
    def test_ignora_acento_e_pontuacao(self, entrada, esperado):
        assert normalizar(entrada) == esperado


class TestMapeamento:
    def test_reconhece_as_colunas_da_lista_de_busca_ativa(self):
        aba = ler(planilha_ba(), "BA.xlsm")[0]
        mapa = mapeamento.adivinhar(aba)
        assert mapa["matricula"] == "ID Aluno"
        assert mapa["nome"] == "Estudante"
        assert mapa["turma"] == "Turma"
        assert mapa["faltas"] == "Faltas totais"
        assert mapa["faltas_seguidas"] == "Faltas seguidas"
        assert mapa["percentual_presenca"] == "% presença"

    def test_reconhece_as_colunas_do_relatorio_completo(self):
        aba = ler(planilha_completa_por_turma(), "relatorio.xlsx")[0]
        mapa = mapeamento.adivinhar(aba)
        assert mapa["matricula"] == "Matrícula"
        assert mapa["nome"] == "Nome"
        assert mapa["dias_letivos"] == "Dias letivos"
        assert mapa["faltas"] == "Faltas no ano"
        assert mapa["faltas_justificadas"] == "Faltas justificadas"
        assert mapa["dias_mes"] == "Dias letivos do mês"
        assert mapa["faltas_mes"] == "Faltas do mês"
        assert mapa["faltas_seguidas"] == "Faltas consecutivas"
        assert mapa["media"] == "Média parcial"
        assert mapa["pe_de_meia"] == "Pé-de-Meia"

    def test_uma_coluna_nao_serve_a_dois_campos(self):
        aba = ler(planilha_completa_por_turma(), "relatorio.xlsx")[0]
        mapa = mapeamento.adivinhar(aba)
        assert len(set(mapa.values())) == len(mapa)

    def test_aponta_o_que_falta_para_a_busca_ativa(self):
        conteudo = b"Nome;Faltas\nAna Ficticia;9\n"
        aba = ler(conteudo, "parcial.csv")[0]
        mapa = mapeamento.adivinhar(aba)
        faltam = [campo.chave for campo in mapeamento.faltando(mapa, TipoImportacao.BUSCA_ATIVA)]
        assert "matricula" in faltam
        assert "turma" in faltam

    def test_relatorio_completo_nao_exige_turma(self):
        aba = ler(planilha_completa_por_turma(), "relatorio.xlsx")[0]
        mapa = mapeamento.adivinhar(aba)
        assert mapeamento.faltando(mapa, TipoImportacao.COMPLETO) == []
