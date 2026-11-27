"""Painel, ficha do aluno, busca ativa e Conselho Tutelar (RF12 a RF18)."""

from sqlalchemy import select

from app.modelos import Aluno, Mensagem, RegistroAluno
from app.modelos.frequencia import SituacaoBuscaAtiva
from app.modelos.mensagem import TipoMensagem
from testes.conftest import entrar
from testes.test_importacao import (
    CABECALHO_COMPLETO,
    LINHAS_COMPLETAS,
    TURMA,
    aplicar,
    enviar_previa,
    planilha,
)


def importar(cliente) -> None:
    conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
    previa = enviar_previa(cliente, conteudo).json()
    resposta = aplicar(cliente, previa["importacao_id"], conteudo)
    assert resposta.status_code == 200, resposta.text


def importar_e_entrar_como(cliente, email: str) -> None:
    """A secretaria importa; depois quem o teste precisa entra no lugar dela.

    Trocar de pessoa exige entrar de novo: o cabeçalho de CSRF acompanha o cookie.
    """
    entrar(cliente, "secretaria@exemplo.test")
    importar(cliente)
    cliente.cookies.clear()
    entrar(cliente, email)


class TestPainel:
    def test_indicadores(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)

        resumo = cliente.get("/frequencia/resumo").json()
        assert resumo["total_de_alunos"] == 3
        assert resumo["com_dados"] == 3
        assert resumo["abaixo_de_75"] == 1  # Bruno
        # 7,5% de 180 dias sao 13,5 faltas: Bruno (50) e Carla (20) passam.
        assert resumo["conselho_tutelar"] == 2
        assert resumo["busca_ativa"] == 1  # Carla
        assert resumo["faltas_justificadas"] == 3
        assert 0.7 < resumo["frequencia_media"] < 0.95

    def test_situacao_de_cada_turma(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)

        resumo = cliente.get("/frequencia/resumo").json()
        assert len(resumo["turmas"]) == 1
        turma = resumo["turmas"][0]
        assert turma["nome"] == "1º EM 5"
        assert turma["alunos"] == 3
        assert turma["faixas"]["entre_50_e_75"] == 1  # Bruno, com 72%
        assert turma["faixas"]["acima_de_90"] == 1  # Ana

    def test_ultima_importacao_aparece_no_painel(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        importar(cliente)
        resumo = cliente.get("/frequencia/resumo").json()
        assert resumo["ultima_importacao"]["arquivo"] == "relatorio.xlsx"
        assert resumo["ultima_importacao"]["por"] == "Secretaria"

    def test_lista_vem_do_pior_para_o_melhor(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        lista = cliente.get("/frequencia/alunos").json()
        nomes = [item["aluno"]["nome"] for item in lista]
        assert nomes[0] == "Bruno Exemplo"
        assert nomes[-1] == "Ana Ficticia"

    def test_filtro_por_tipo_de_alerta(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        lista = cliente.get("/frequencia/alunos?alerta=busca_ativa").json()
        assert [item["aluno"]["nome"] for item in lista] == ["Carla Amostra"]

    def test_filtro_de_quem_tem_alerta(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        lista = cliente.get("/frequencia/alunos?com_alerta=true").json()
        assert "Ana Ficticia" not in [item["aluno"]["nome"] for item in lista]

    def test_busca_por_nome_e_matricula(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        assert len(cliente.get("/frequencia/alunos?q=Carla").json()) == 1
        assert len(cliente.get("/frequencia/alunos?q=20260002").json()) == 1

    def test_professor_so_ve_a_turma_dele(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        importar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.ef@exemplo.test")  # leciona na 9º EF AF 1
        assert cliente.get("/frequencia/alunos").json() == []
        assert cliente.get("/frequencia/resumo").json()["total_de_alunos"] == 0

    def test_faixa_vem_calculada_para_o_grafico(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        por_nome = {
            item["aluno"]["nome"]: item for item in cliente.get("/frequencia/alunos").json()
        }
        assert por_nome["Ana Ficticia"]["faixa"] == "acima_de_90"
        assert por_nome["Bruno Exemplo"]["faixa"] == "entre_50_e_75"


class TestFichaDoAluno:
    def test_ficha_traz_numeros_alertas_e_explicacao(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        bruno = banco.scalar(select(Aluno).where(Aluno.matricula == "20260002"))

        ficha = cliente.get(f"/alunos/{bruno.id}/frequencia").json()
        assert ficha["aluno"]["nome"] == "Bruno Exemplo"
        assert ficha["retrato"]["faltas"] == 50
        assert ficha["limite_conselho_tutelar"] == 13.5
        tipos = {alerta["tipo"] for alerta in ficha["alertas"]}
        assert "reprovacao_por_falta" in tipos
        assert "conselho_tutelar" in tipos
        assert any("LDB" in alerta["explicacao"] for alerta in ficha["alertas"])

    def test_evolucao_guarda_cada_importacao(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        importar(cliente)
        ana = banco.scalar(select(Aluno).where(Aluno.matricula == "20260001"))
        ficha = cliente.get(f"/alunos/{ana.id}/frequencia").json()
        assert len(ficha["evolucao"]) == 2

    def test_consulta_da_ficha_fica_na_auditoria(self, cliente, escola, banco, turmas, equipe):
        from app.modelos import Auditoria

        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        ana = banco.scalar(select(Aluno).where(Aluno.matricula == "20260001"))
        cliente.get(f"/alunos/{ana.id}/frequencia")
        registro = banco.scalar(
            select(Auditoria).where(Auditoria.acao == "ficha_de_frequencia_consultada")
        )
        assert registro is not None

    def test_professor_nao_abre_ficha_de_outra_turma(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        importar(cliente)
        ana = banco.scalar(select(Aluno).where(Aluno.matricula == "20260001"))
        cliente.cookies.clear()

        entrar(cliente, "professor.ef@exemplo.test")
        assert cliente.get(f"/alunos/{ana.id}/frequencia").status_code == 403

    def test_registro_no_historico_do_aluno(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        carla = banco.scalar(select(Aluno).where(Aluno.matricula == "20260003"))

        resposta = cliente.post(
            f"/alunos/{carla.id}/registros",
            json={"tipo": "contato", "texto": "Falei com a avó; ela vem na quinta."},
        )
        assert resposta.status_code == 201, resposta.text
        ficha = cliente.get(f"/alunos/{carla.id}/frequencia").json()
        assert ficha["historico"][0]["texto"].startswith("Falei com a avó")
        assert ficha["historico"][0]["autor"]["nome"] == "Direcao"


class TestBuscaAtiva:
    def abrir(self, cliente, banco, matricula="20260003"):
        aluno = banco.scalar(select(Aluno).where(Aluno.matricula == matricula))
        return aluno, cliente.post(
            "/buscas-ativas",
            json={"aluno_id": aluno.id, "motivo": "6 dias seguidos sem vir"},
        )

    def test_abrir_publica_no_grupo_da_turma(self, cliente, escola, banco, turmas, equipe):
        importar_e_entrar_como(cliente, "especialista@exemplo.test")
        aluno, resposta = self.abrir(cliente, banco)
        assert resposta.status_code == 201, resposta.text
        assert resposta.json()["situacao"] == "aberta"

        mensagem = banco.scalar(
            select(Mensagem)
            .where(Mensagem.tipo == TipoMensagem.REGISTRO)
            .order_by(Mensagem.id.desc())
        )
        assert mensagem is not None
        assert mensagem.conteudo_json["aluno_id"] == aluno.id
        assert "Busca ativa aberta para Carla Amostra" in mensagem.conteudo_json["texto"]

    def test_nao_abre_duas_vezes(self, cliente, escola, banco, turmas, equipe):
        importar_e_entrar_como(cliente, "especialista@exemplo.test")
        self.abrir(cliente, banco)
        _, segunda = self.abrir(cliente, banco)
        assert segunda.status_code == 409

    def test_professor_nao_abre_busca_ativa(self, cliente, escola, banco, turmas, equipe):
        importar_e_entrar_como(cliente, "professor.em@exemplo.test")
        aluno = banco.scalar(select(Aluno).where(Aluno.matricula == "20260003"))
        resposta = cliente.post("/buscas-ativas", json={"aluno_id": aluno.id})
        assert resposta.status_code == 403

    def test_registrar_contato_e_encerrar(self, cliente, escola, banco, turmas, equipe):
        importar_e_entrar_como(cliente, "especialista@exemplo.test")
        aluno, resposta = self.abrir(cliente, banco)
        busca_id = resposta.json()["id"]

        contato = cliente.post(
            f"/buscas-ativas/{busca_id}/registros",
            json={"texto": "Liguei para a mãe; disse que ele volta segunda."},
        )
        assert contato.status_code == 201, contato.text

        encerrada = cliente.patch(
            f"/buscas-ativas/{busca_id}",
            json={"resultado": "retornou", "observacao": "Voltou na segunda."},
        )
        assert encerrada.status_code == 200, encerrada.text
        assert encerrada.json()["situacao"] == SituacaoBuscaAtiva.ENCERRADA

        registros = list(
            banco.scalars(select(RegistroAluno).where(RegistroAluno.aluno_id == aluno.id))
        )
        assert len(registros) == 3  # abertura, contato e encerramento

    def test_aluno_que_voltou_perde_o_alerta_de_busca_ativa(
        self, cliente, escola, banco, turmas, equipe
    ):
        from app.modelos import Alerta
        from app.modelos.frequencia import TipoAlerta

        importar_e_entrar_como(cliente, "especialista@exemplo.test")
        aluno, resposta = self.abrir(cliente, banco)
        cliente.patch(f"/buscas-ativas/{resposta.json()['id']}", json={"resultado": "retornou"})

        banco.expire_all()
        abertos = list(
            banco.scalars(
                select(Alerta).where(
                    Alerta.aluno_id == aluno.id,
                    Alerta.tipo == TipoAlerta.BUSCA_ATIVA,
                    Alerta.resolvido_em.is_(None),
                )
            )
        )
        assert abertos == []

    def test_lista_de_buscas_abertas(self, cliente, escola, banco, turmas, equipe):
        importar_e_entrar_como(cliente, "especialista@exemplo.test")
        self.abrir(cliente, banco)
        abertas = cliente.get("/buscas-ativas").json()
        assert len(abertas) == 1
        assert abertas[0]["aluno"]["nome"] == "Carla Amostra"


class TestConselhoTutelar:
    def test_relacao_traz_quem_passou_do_limite(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)

        relacao = cliente.get("/conselho-tutelar/relacao").json()
        assert relacao["total"] == 2
        assert [linha["nome"] for linha in relacao["linhas"]] == [
            "Bruno Exemplo",
            "Carla Amostra",
        ]
        linha = relacao["linhas"][0]
        assert linha["nome"] == "Bruno Exemplo"
        assert linha["faltas"] == 50
        assert linha["faltas_justificadas"] == 0
        assert linha["limite"] == 13.5

    def test_texto_pronto_para_copiar(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "direcao@exemplo.test")
        importar(cliente)
        texto = cliente.get("/conselho-tutelar/relacao").json()["texto"]
        assert "Bruno Exemplo" in texto
        assert "LDB, art. 12, VIII" in texto
        assert "nenhuma justificada" in texto

    def test_relacao_conta_as_justificadas(self, cliente, escola, banco, turmas, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        linhas = [["20260002", "Bruno Exemplo", TURMA, 180, 50, 12, 20, 8, 2, 55.0]]
        conteudo = planilha(CABECALHO_COMPLETO, linhas)
        previa = enviar_previa(cliente, conteudo).json()
        aplicar(cliente, previa["importacao_id"], conteudo)
        cliente.cookies.clear()

        entrar(cliente, "direcao@exemplo.test")
        texto = cliente.get("/conselho-tutelar/relacao").json()["texto"]
        assert "das quais 12 justificadas" in texto

    def test_professor_nao_gera_a_relacao(self, cliente, escola, banco, turmas, equipe):
        importar_e_entrar_como(cliente, "professor.em@exemplo.test")
        assert cliente.get("/conselho-tutelar/relacao").status_code == 403
