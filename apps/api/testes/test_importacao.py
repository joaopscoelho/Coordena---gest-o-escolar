"""Importação de planilha, do arquivo ao alerta (RF30 a RF34)."""

import io
import json

from openpyxl import Workbook
from sqlalchemy import select

from app.modelos import Alerta, Aluno, FrequenciaSnapshot, Importacao, MapeamentoColunas
from app.modelos.frequencia import SituacaoImportacao, TipoAlerta
from testes.conftest import entrar


def planilha(cabecalho: list[str], linhas: list[list], aba_nome: str = "Export") -> bytes:
    livro = Workbook()
    aba = livro.active
    aba.title = aba_nome
    aba.append(cabecalho)
    for linha in linhas:
        aba.append(linha)
    memoria = io.BytesIO()
    livro.save(memoria)
    return memoria.getvalue()


CABECALHO_COMPLETO = [
    "Matrícula",
    "Nome",
    "Turma",
    "Dias letivos",
    "Faltas no ano",
    "Faltas justificadas",
    "Dias letivos do mês",
    "Faltas do mês",
    "Faltas consecutivas",
    "Média parcial",
]

TURMA = "1º EM REG 5 - 2079510"

# Ana: frequência boa. Bruno: abaixo de 75% e acima do limite do Conselho.
# Carla: 6 faltas seguidas, caso de busca ativa.
LINHAS_COMPLETAS = [
    ["20260001", "Ana Ficticia", TURMA, 180, 9, 2, 20, 1, 0, 85.0],
    ["20260002", "Bruno Exemplo", TURMA, 180, 50, 0, 20, 8, 2, 55.0],
    ["20260003", "Carla Amostra", TURMA, 180, 20, 1, 20, 6, 6, 70.0],
]


def enviar_previa(cliente, conteudo: bytes, tipo="completo", mapa=None, nome="relatorio.xlsx"):
    dados = {"tipo": tipo}
    if mapa is not None:
        dados["mapa"] = json.dumps(mapa)
    return cliente.post(
        "/importacoes",
        files={
            "arquivo": (
                nome,
                conteudo,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data=dados,
    )


def aplicar(cliente, importacao_id: int, conteudo: bytes, mapa=None, nome="relatorio.xlsx"):
    dados = {}
    if mapa is not None:
        dados["mapa"] = json.dumps(mapa)
    return cliente.post(
        f"/importacoes/{importacao_id}/aplicar",
        files={
            "arquivo": (
                nome,
                conteudo,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data=dados,
    )


class TestPrevia:
    def test_previa_reconhece_colunas_e_conta_linhas(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        resposta = enviar_previa(cliente, planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS))
        assert resposta.status_code == 201, resposta.text
        previa = resposta.json()

        assert previa["linhas_validas"] == 3
        assert previa["erros"] == []
        assert previa["mapa"]["matricula"] == "Matrícula"
        assert previa["mapa"]["faltas"] == "Faltas no ano"
        assert len(previa["alunos_novos"]) == 3
        assert previa["exemplo"][0]["nome"] == "Ana Ficticia"

    def test_previa_nao_grava_aluno_nenhum(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        enviar_previa(cliente, planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS))
        assert banco.scalar(select(Aluno).where(Aluno.matricula == "20260001")) is None

    def test_previa_mostra_os_alertas_que_vao_surgir(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, conteudo).json()
        # Alunos novos ainda não existem, então não há alerta a comparar; aplica e repete.
        aplicar(cliente, previa["importacao_id"], conteudo)

        segunda = enviar_previa(cliente, conteudo).json()
        assert segunda["alunos_conhecidos"] == 3
        assert segunda["alertas_que_surgem"] == []

    def test_linha_com_numero_invalido_vira_erro(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        linhas = [
            *LINHAS_COMPLETAS,
            ["20260004", "Davi Teste", TURMA, 180, "muitas", 0, 20, 0, 0, 60.0],
        ]
        previa = enviar_previa(cliente, planilha(CABECALHO_COMPLETO, linhas)).json()
        assert previa["linhas_validas"] == 3
        assert len(previa["erros"]) == 1
        assert previa["erros"][0]["coluna"] == "Faltas no ano"

    def test_mais_faltas_que_dias_letivos_e_recusado(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        linhas = [["20260009", "Erro Ficticio", TURMA, 100, 200, 0, 20, 0, 0, 50.0]]
        previa = enviar_previa(cliente, planilha(CABECALHO_COMPLETO, linhas)).json()
        assert previa["linhas_validas"] == 0
        assert "200 faltas em 100 dias letivos" in previa["erros"][0]["mensagem"]

    def test_professor_nao_importa(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        resposta = enviar_previa(cliente, planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS))
        assert resposta.status_code == 403

    def test_mapeamento_incompleto_explica_o_que_falta(self, cliente, escola, banco, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(["Coluna A", "Coluna B"], [["x", "y"]])
        resposta = enviar_previa(cliente, conteudo)
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "mapeamento_incompleto"
        assert "Matrícula" in resposta.json()["detail"]["mensagem"]

    def test_mapa_enviado_a_mao_tem_preferencia(self, cliente, escola, banco, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(["Codigo", "Quem", "Ausencias"], [["20260001", "Ana Ficticia", 9]])
        mapa = {"matricula": "Codigo", "nome": "Quem", "faltas": "Ausencias"}
        previa = enviar_previa(cliente, conteudo, mapa=mapa).json()
        assert previa["linhas_validas"] == 1
        assert previa["mapa"]["nome"] == "Quem"


class TestAplicacao:
    def test_aplicar_cria_alunos_retratos_e_alertas(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, conteudo).json()
        resposta = aplicar(cliente, previa["importacao_id"], conteudo)
        assert resposta.status_code == 200, resposta.text

        resumo = resposta.json()["resumo"]
        assert resumo["alunos_criados"] == 3
        assert banco.scalar(select(Aluno).where(Aluno.matricula == "20260002")) is not None
        assert len(list(banco.scalars(select(FrequenciaSnapshot)))) == 3

        alertas = {
            (alerta.aluno.nome, alerta.tipo)
            for alerta in banco.scalars(select(Alerta).where(Alerta.resolvido_em.is_(None)))
        }
        assert ("Bruno Exemplo", TipoAlerta.REPROVACAO_POR_FALTA) in alertas
        assert ("Bruno Exemplo", TipoAlerta.CONSELHO_TUTELAR) in alertas
        assert ("Carla Amostra", TipoAlerta.BUSCA_ATIVA) in alertas
        assert ("Ana Ficticia", TipoAlerta.REPROVACAO_POR_FALTA) not in alertas

    def test_turma_que_nao_existe_e_criada_pelo_codigo(self, cliente, escola, banco, equipe):
        """A planilha pode trazer uma turma que ainda não foi cadastrada."""
        from app.modelos import Turma

        entrar(cliente, "secretaria@exemplo.test")
        nova = "3º EM REG 2 - 2079599"
        linhas = [["20260010", "Davi Ficticio", nova, 180, 10, 0, 20, 1, 0, 80.0]]
        conteudo = planilha(CABECALHO_COMPLETO, linhas)

        previa = enviar_previa(cliente, conteudo).json()
        assert previa["turmas_novas"] == ["3º EM 2"]
        aplicar(cliente, previa["importacao_id"], conteudo)

        turma = banco.scalar(select(Turma).where(Turma.codigo_externo == "2079599"))
        assert turma is not None
        assert turma.nome_exibicao == "3º EM 2"
        aluno = banco.scalar(select(Aluno).where(Aluno.matricula == "20260010"))
        assert aluno.turma_id == turma.id

    def test_segunda_importacao_fecha_alerta_que_deixou_de_valer(
        self, cliente, escola, banco, turmas, equipe
    ):
        entrar(cliente, "secretaria@exemplo.test")
        primeiro = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, primeiro).json()
        aplicar(cliente, previa["importacao_id"], primeiro)

        # Carla voltou: zero faltas seguidas.
        recuperada = [
            ["20260003", "Carla Amostra", TURMA, 180, 20, 1, 20, 0, 0, 70.0],
        ]
        segundo = planilha(CABECALHO_COMPLETO, recuperada)
        previa2 = enviar_previa(cliente, segundo).json()
        assert any(item["tipo"] == "busca_ativa" for item in previa2["alertas_que_somem"])
        aplicar(cliente, previa2["importacao_id"], segundo)

        carla = banco.scalar(select(Aluno).where(Aluno.matricula == "20260003"))
        abertos = list(
            banco.scalars(
                select(Alerta).where(
                    Alerta.aluno_id == carla.id,
                    Alerta.tipo == TipoAlerta.BUSCA_ATIVA,
                    Alerta.resolvido_em.is_(None),
                )
            )
        )
        assert abertos == []

    def test_arquivo_diferente_da_previa_e_recusado(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        previa = enviar_previa(cliente, planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)).json()
        outro = planilha(["Matrícula", "Nome", "Faltas"], [["20260001", "Ana", 3]])
        resposta = aplicar(cliente, previa["importacao_id"], outro)
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "arquivo_diferente"

    def test_mapeamento_fica_guardado_para_a_proxima(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, conteudo).json()
        aplicar(cliente, previa["importacao_id"], conteudo)

        guardado = banco.scalar(select(MapeamentoColunas))
        assert guardado is not None
        assert guardado.vezes_usado == 1
        assert guardado.mapa_json["faltas"] == "Faltas no ano"

        lista = cliente.get("/importacoes/mapeamentos").json()
        assert len(lista) == 1


class TestDesfazer:
    def test_desfazer_remove_retratos_e_alertas(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, conteudo).json()
        aplicar(cliente, previa["importacao_id"], conteudo)

        resposta = cliente.post(f"/importacoes/{previa['importacao_id']}/desfazer")
        assert resposta.status_code == 200, resposta.text
        assert resposta.json()["retratos_removidos"] == 3

        assert list(banco.scalars(select(FrequenciaSnapshot))) == []
        assert list(banco.scalars(select(Alerta))) == []
        banco.expire_all()
        importacao = banco.get(Importacao, previa["importacao_id"])
        assert importacao.situacao == SituacaoImportacao.DESFEITA

    def test_so_a_ultima_pode_ser_desfeita(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        primeiro = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        um = enviar_previa(cliente, primeiro).json()
        aplicar(cliente, um["importacao_id"], primeiro)

        segundo = planilha(CABECALHO_COMPLETO, [LINHAS_COMPLETAS[0]])
        dois = enviar_previa(cliente, segundo).json()
        aplicar(cliente, dois["importacao_id"], segundo)

        resposta = cliente.post(f"/importacoes/{um['importacao_id']}/desfazer")
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "nao_pode_desfazer"

    def test_historico_mostra_quem_importou(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, conteudo).json()
        aplicar(cliente, previa["importacao_id"], conteudo)

        historico = cliente.get("/importacoes").json()
        assert historico[0]["arquivo_nome"] == "relatorio.xlsx"
        assert historico[0]["situacao"] == "aplicada"
        assert historico[0]["criado_por"]["nome"] == "Secretaria"


class TestListaDeBuscaAtiva:
    CABECALHO_BA = [
        "ID Aluno",
        "Estudante",
        "Turma",
        "% presença",
        "Faltas seguidas",
        "Faltas totais",
    ]

    def test_lista_ba_abre_alertas_sem_mexer_nas_medias(
        self, cliente, escola, banco, turmas, equipe
    ):
        entrar(cliente, "secretaria@exemplo.test")
        # Primeiro o relatório completo, que dá as médias do ano.
        completo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, completo).json()
        aplicar(cliente, previa["importacao_id"], completo)

        # Agora a lista "BA" de 30 dias, só com quem está em alerta.
        linhas_ba = [["20260001", "Ana Ficticia", TURMA, 0.70, 6, 9]]
        conteudo = planilha(self.CABECALHO_BA, linhas_ba)
        previa_ba = enviar_previa(cliente, conteudo, tipo="busca_ativa", nome="BA.xlsm").json()
        assert previa_ba["dias_letivos_estimados"] == 30
        assert "30 dias letivos" in (previa_ba["aviso_de_dias_letivos"] or "")

        aplicar(cliente, previa_ba["importacao_id"], conteudo, nome="BA.xlsm")

        ana = banco.scalar(select(Aluno).where(Aluno.matricula == "20260001"))
        abertos = {
            alerta.tipo
            for alerta in banco.scalars(
                select(Alerta).where(Alerta.aluno_id == ana.id, Alerta.resolvido_em.is_(None))
            )
        }
        assert TipoAlerta.BUSCA_ATIVA in abertos

    def test_lista_ba_nao_fecha_alerta_de_quem_nao_aparece(
        self, cliente, escola, banco, turmas, equipe
    ):
        entrar(cliente, "secretaria@exemplo.test")
        completo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
        previa = enviar_previa(cliente, completo).json()
        aplicar(cliente, previa["importacao_id"], completo)

        bruno = banco.scalar(select(Aluno).where(Aluno.matricula == "20260002"))
        antes = len(
            list(
                banco.scalars(
                    select(Alerta).where(Alerta.aluno_id == bruno.id, Alerta.resolvido_em.is_(None))
                )
            )
        )
        assert antes >= 2

        # A lista "BA" só traz a Ana. O Bruno não pode perder os alertas dele.
        conteudo = planilha(self.CABECALHO_BA, [["20260001", "Ana Ficticia", TURMA, 0.70, 6, 9]])
        previa_ba = enviar_previa(cliente, conteudo, tipo="busca_ativa", nome="BA.xlsm").json()
        assert previa_ba["alertas_que_somem"] == []
        aplicar(cliente, previa_ba["importacao_id"], conteudo, nome="BA.xlsm")

        banco.expire_all()
        depois = len(
            list(
                banco.scalars(
                    select(Alerta).where(Alerta.aluno_id == bruno.id, Alerta.resolvido_em.is_(None))
                )
            )
        )
        assert depois == antes
