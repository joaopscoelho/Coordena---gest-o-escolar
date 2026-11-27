"""Calendário letivo e faltas justificadas pela API (RF19 a RF26)."""

from sqlalchemy import select

from app.modelos import Aluno, Auditoria, Aviso, Mensagem
from testes.conftest import entrar
from testes.test_importacao import (
    CABECALHO_COMPLETO,
    LINHAS_COMPLETAS,
    aplicar,
    enviar_previa,
    planilha,
)

# Calendário 2026 da rede (RN09).
CALENDARIO_2026 = {
    "ano": 2026,
    "inicio": "2026-02-04",
    "fim": "2026-12-18",
    "periodos": [
        {"nome": "1º trimestre", "inicio": "2026-02-04", "fim": "2026-05-15"},
        {"nome": "2º trimestre", "inicio": "2026-05-18", "fim": "2026-09-04"},
        {"nome": "3º trimestre", "inicio": "2026-09-08", "fim": "2026-12-18"},
    ],
}


def criar_calendario(cliente, **extras):
    corpo = {**CALENDARIO_2026, **extras}
    return cliente.post("/calendario", json=corpo)


class TestCadastroDoCalendario:
    def test_direcao_cadastra_o_ano_letivo(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = criar_calendario(cliente)
        assert resposta.status_code == 201, resposta.text
        dados = resposta.json()
        assert dados["ano"] == 2026
        assert len(dados["periodos"]) == 3
        assert dados["dias_letivos"] > 200

    def test_cada_trimestre_tem_a_propria_contagem(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        dados = criar_calendario(cliente).json()
        por_nome = {periodo["nome"]: periodo for periodo in dados["periodos"]}
        assert por_nome["1º trimestre"]["dias_letivos"] > 60
        soma = sum(periodo["dias_letivos"] for periodo in dados["periodos"])
        assert abs(soma - dados["dias_letivos"]) <= 5  # as bordas entre trimestres

    def test_nao_cadastra_o_mesmo_ano_duas_vezes(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        repetido = criar_calendario(cliente)
        assert repetido.status_code == 422
        assert "já está cadastrado" in repetido.json()["detail"]["mensagem"]

    def test_fim_antes_do_inicio_e_recusado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = criar_calendario(cliente, inicio="2026-12-18", fim="2026-02-04")
        assert resposta.status_code == 422

    def test_secretaria_nao_cadastra_calendario(self, cliente, escola, banco, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        assert criar_calendario(cliente).status_code == 403

    def test_professor_consegue_ver_o_calendario(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        assert cliente.get("/calendario/2026").status_code == 200


class TestDiasDoCalendario:
    def test_recesso_diminui_os_dias_letivos(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        antes = criar_calendario(cliente).json()["dias_letivos"]

        resposta = cliente.post(
            "/calendario/2026/dias",
            json={
                "inicio": "2026-07-20",
                "fim": "2026-07-31",
                "nome": "Recesso de julho",
                "tipo": "recesso",
            },
        )
        assert resposta.status_code == 201, resposta.text
        assert resposta.json()["dias_letivos"] == antes - 10

    def test_sabado_letivo_soma_um_dia(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        antes = criar_calendario(cliente).json()["dias_letivos"]
        resposta = cliente.post(
            "/calendario/2026/dias",
            json={"inicio": "2026-03-14", "nome": "Sábado letivo", "tipo": "sabado_letivo"},
        )
        assert resposta.json()["dias_letivos"] == antes + 1

    def test_sabado_letivo_precisa_cair_num_sabado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        resposta = cliente.post(
            "/calendario/2026/dias",
            json={"inicio": "2026-03-11", "nome": "Quarta", "tipo": "sabado_letivo"},
        )
        assert resposta.status_code == 422
        assert "sábado" in resposta.json()["detail"]["mensagem"]

    def test_apagar_um_dia_devolve_a_contagem(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        antes = criar_calendario(cliente).json()["dias_letivos"]
        dados = cliente.post(
            "/calendario/2026/dias",
            json={"inicio": "2026-04-21", "nome": "Tiradentes", "tipo": "feriado"},
        ).json()
        dia_id = dados["dias"][0]["id"]
        assert dados["dias_letivos"] == antes - 1

        cliente.delete(f"/calendario/2026/dias/{dia_id}")
        assert cliente.get("/calendario/2026").json()["dias_letivos"] == antes

    def test_alerta_quando_o_ano_nao_fecha_200_dias(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        dados = criar_calendario(cliente, inicio="2026-02-04", fim="2026-10-30").json()
        assert dados["fecha_o_minimo"] is False
        assert dados["faltam_para_o_minimo"] > 0

    def test_hoje_e_dia_letivo(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        resposta = cliente.get("/calendario/2026/hoje")
        assert resposta.status_code == 200
        assert "letivo" in resposta.json()


class TestEventos:
    def test_criar_evento(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        resposta = cliente.post(
            "/calendario/2026/eventos",
            json={
                "titulo": "Conselho de classe",
                "tipo": "conselho_de_classe",
                "inicio": "2026-12-03",
                "hora": "18:00:00",
                "publico": "equipe",
            },
        )
        assert resposta.status_code == 201, resposta.text
        assert resposta.json()["titulo"] == "Conselho de classe"

    def test_evento_pode_virar_comunicado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        cliente.post(
            "/calendario/2026/eventos",
            json={
                "titulo": "Reunião de pais",
                "tipo": "reuniao",
                "inicio": "2026-12-05",
                "descricao": "No pátio coberto.",
                "avisar_no_canal": True,
            },
        )
        comunicados = cliente.get("/comunicados").json()
        assert [item["titulo"] for item in comunicados] == ["Reunião de pais"]

    def test_aviso_dos_eventos_proximos(self, cliente, escola, banco, equipe):
        from app.core.tempo import hoje_na_escola

        entrar(cliente, "direcao@exemplo.test")
        hoje = hoje_na_escola()
        cliente.post(
            "/calendario",
            json={
                "ano": hoje.year,
                "inicio": f"{hoje.year}-02-04",
                "fim": f"{hoje.year}-12-18",
                "periodos": [],
            },
        )
        cliente.post(
            f"/calendario/{hoje.year}/eventos",
            json={"titulo": "Prazo dos diários", "tipo": "prazo", "inicio": hoje.isoformat()},
        )

        resposta = cliente.post(f"/calendario/{hoje.year}/avisos")
        assert resposta.json()["eventos_avisados"] == 1

        cliente.cookies.clear()
        entrar(cliente, "professor.em@exemplo.test")
        titulos = [aviso["titulo"] for aviso in cliente.get("/avisos").json()]
        assert "Prazo dos diários" in titulos

    def test_nao_avisa_duas_vezes_o_mesmo_evento(self, cliente, escola, banco, equipe):
        from app.core.tempo import hoje_na_escola

        entrar(cliente, "direcao@exemplo.test")
        hoje = hoje_na_escola()
        cliente.post(
            "/calendario",
            json={"ano": hoje.year, "inicio": f"{hoje.year}-02-04", "fim": f"{hoje.year}-12-18"},
        )
        cliente.post(
            f"/calendario/{hoje.year}/eventos",
            json={"titulo": "Prazo", "tipo": "prazo", "inicio": hoje.isoformat()},
        )
        cliente.post(f"/calendario/{hoje.year}/avisos")
        segunda = cliente.post(f"/calendario/{hoje.year}/avisos")
        assert segunda.json()["eventos_avisados"] == 0


def importar_frequencia(cliente) -> None:
    conteudo = planilha(CABECALHO_COMPLETO, LINHAS_COMPLETAS)
    previa = enviar_previa(cliente, conteudo).json()
    aplicar(cliente, previa["importacao_id"], conteudo)


class TestFaltasJustificadas:
    def preparar(self, cliente, banco) -> Aluno:
        entrar(cliente, "secretaria@exemplo.test")
        importar_frequencia(cliente)
        cliente.cookies.clear()
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        return banco.scalar(select(Aluno).where(Aluno.matricula == "20260002"))

    def test_conferir_conta_os_dias_letivos(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        resposta = cliente.post(
            "/faltas-justificadas/conferir",
            json={"aluno_id": aluno.id, "inicio": "2026-03-09", "fim": "2026-03-13"},
        )
        assert resposta.status_code == 200, resposta.text
        assert resposta.json()["dias_letivos"] == 5

    def test_conferir_desconta_feriado(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            "/calendario/2026/dias",
            json={"inicio": "2026-03-11", "nome": "Feriado", "tipo": "feriado"},
        )
        resposta = cliente.post(
            "/faltas-justificadas/conferir",
            json={"aluno_id": aluno.id, "inicio": "2026-03-09", "fim": "2026-03-13"},
        )
        assert resposta.json()["dias_letivos"] == 4

    def test_registrar_justificativa(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        resposta = cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={
                "inicio": "2026-03-09",
                "fim": "2026-03-13",
                "motivo": "atestado",
                "observacao": "Atestado entregue na secretaria.",
            },
        )
        assert resposta.status_code == 201, resposta.text
        dados = resposta.json()
        assert dados["justificativa"]["dias_letivos"] == 5
        assert dados["justificativa"]["motivo"] == "atestado"
        assert dados["justificativa"]["sai_da_conta"] is False

    def test_atestado_avisa_que_a_falta_continua_contando(self, cliente, escola, banco, equipe):
        """RN06 - o engano mais comum na escola."""
        aluno = self.preparar(cliente, banco)
        resposta = cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={"inicio": "2026-03-09", "fim": "2026-03-13", "motivo": "atestado"},
        )
        avisos = " ".join(aviso["texto"] for aviso in resposta.json()["avisos"])
        assert "não tira a falta da conta" in avisos

    def test_exercicios_domiciliares_saem_da_conta(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        resposta = cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={
                "inicio": "2026-03-09",
                "fim": "2026-04-10",
                "motivo": "exercicios_domiciliares",
            },
        )
        justificativa = resposta.json()["justificativa"]
        assert justificativa["sai_da_conta"] is True
        assert "1.044" in justificativa["base_legal"]

    def test_periodos_nao_podem_se_sobrepor(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        corpo = {"inicio": "2026-03-09", "fim": "2026-03-13", "motivo": "atestado"}
        assert (
            cliente.post(f"/alunos/{aluno.id}/faltas-justificadas", json=corpo).status_code == 201
        )
        repetida = cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={"inicio": "2026-03-11", "fim": "2026-03-18", "motivo": "atestado"},
        )
        assert repetida.status_code == 422
        assert "Já existe uma justificativa" in repetida.json()["detail"]["mensagem"]

    def test_periodo_maior_que_as_faltas_registradas_avisa(self, cliente, escola, banco, equipe):
        """RF22 - Ana tem 9 faltas; um período de 20 dias letivos não fecha."""
        entrar(cliente, "secretaria@exemplo.test")
        importar_frequencia(cliente)
        cliente.cookies.clear()
        entrar(cliente, "direcao@exemplo.test")
        criar_calendario(cliente)
        ana = banco.scalar(select(Aluno).where(Aluno.matricula == "20260001"))

        resposta = cliente.post(
            "/faltas-justificadas/conferir",
            json={"aluno_id": ana.id, "inicio": "2026-03-02", "fim": "2026-03-27"},
        )
        avisos = " ".join(aviso["texto"] for aviso in resposta.json()["avisos"])
        assert "9 faltas registradas" in avisos

    def test_professores_sao_avisados_sem_o_motivo(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={
                "inicio": "2026-03-09",
                "fim": "2026-03-13",
                "motivo": "atestado",
                "detalhe": "Cirurgia no joelho",
            },
        )
        avisos = list(banco.scalars(select(Aviso).where(Aviso.titulo == "Falta justificada")))
        assert avisos
        texto = " ".join(aviso.texto or "" for aviso in avisos)
        assert "falta justificada" in texto
        assert "Cirurgia" not in texto
        assert "atestado" not in texto.lower()

    def test_exercicios_domiciliares_pedem_atividades(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={
                "inicio": "2026-03-09",
                "fim": "2026-04-10",
                "motivo": "exercicios_domiciliares",
            },
        )
        avisos = list(banco.scalars(select(Aviso).where(Aviso.titulo == "Falta justificada")))
        texto = " ".join(aviso.texto or "" for aviso in avisos)
        assert "preparar atividades" in texto

    def test_registro_vai_para_o_grupo_da_turma(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={"inicio": "2026-03-09", "fim": "2026-03-13", "motivo": "atestado"},
        )
        mensagens = list(banco.scalars(select(Mensagem)))
        textos = " ".join(str(mensagem.conteudo_json) for mensagem in mensagens)
        assert "falta justificada" in textos
        assert "atestado" not in textos.lower()

    def test_professor_ve_o_periodo_mas_nao_o_motivo(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={
                "inicio": "2026-03-09",
                "fim": "2026-03-13",
                "motivo": "atestado",
                "detalhe": "Cirurgia no joelho",
            },
        )
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        lista = cliente.get(f"/alunos/{aluno.id}/faltas-justificadas").json()
        assert len(lista) == 1
        assert lista[0]["dias_letivos"] == 5
        assert lista[0]["motivo"] is None
        assert lista[0]["detalhe"] is None
        assert lista[0]["observacao"] is None

    def test_especialista_ve_o_motivo(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={"inicio": "2026-03-09", "fim": "2026-03-13", "motivo": "atestado"},
        )
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        lista = cliente.get(f"/alunos/{aluno.id}/faltas-justificadas").json()
        assert lista[0]["motivo_em_palavras"] == "Atestado médico"

    def test_professor_nao_registra_justificativa(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.cookies.clear()
        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={"inicio": "2026-05-04", "fim": "2026-05-08", "motivo": "atestado"},
        )
        assert resposta.status_code == 403

    def test_consulta_do_motivo_fica_na_auditoria(self, cliente, escola, banco, equipe):
        aluno = self.preparar(cliente, banco)
        cliente.post(
            f"/alunos/{aluno.id}/faltas-justificadas",
            json={"inicio": "2026-03-09", "fim": "2026-03-13", "motivo": "atestado"},
        )
        cliente.get(f"/alunos/{aluno.id}/faltas-justificadas")
        registro = banco.scalar(
            select(Auditoria).where(Auditoria.acao == "motivo_de_falta_justificada_consultado")
        )
        assert registro is not None

    def test_sem_calendario_avisa_e_conta_dias_de_semana(self, cliente, escola, banco, equipe):
        entrar(cliente, "secretaria@exemplo.test")
        importar_frequencia(cliente)
        aluno = banco.scalar(select(Aluno).where(Aluno.matricula == "20260002"))

        resposta = cliente.post(
            "/faltas-justificadas/conferir",
            json={"aluno_id": aluno.id, "inicio": "2026-03-09", "fim": "2026-03-13"},
        )
        assert resposta.json()["dias_letivos"] == 5
        avisos = " ".join(aviso["texto"] for aviso in resposta.json()["avisos"])
        assert "calendário deste ano não está cadastrado" in avisos
