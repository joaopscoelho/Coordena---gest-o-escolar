"""Central de avisos e notificações push (RF37, RF38)."""

from datetime import datetime

import pytest

from app.modelos.aviso import PreferenciaNotificacao
from app.servicos.push import dentro_do_silencio_noturno, deve_notificar_agora
from testes.conftest import entrar


def preferencia(**ajustes) -> PreferenciaNotificacao:
    padrao = {
        "usuario_id": 1,
        "silencio_noturno": True,
        "hora_inicio_silencio": 19,
        "hora_fim_silencio": 7,
        "silencio_fim_de_semana": True,
        "resumo_diario": False,
    }
    padrao.update(ajustes)
    return PreferenciaNotificacao(**padrao)


# Quarta-feira, 26/11/2026.
QUARTA_14H = datetime(2026, 11, 26, 14, 0)
QUARTA_20H = datetime(2026, 11, 26, 20, 0)
QUARTA_6H = datetime(2026, 11, 26, 6, 0)
SABADO_10H = datetime(2026, 11, 28, 10, 0)
DOMINGO_15H = datetime(2026, 11, 29, 15, 0)


class TestSilencioCombinado:
    def test_dia_de_semana_em_horario_de_aula_notifica(self):
        assert deve_notificar_agora(preferencia(), QUARTA_14H) is True

    @pytest.mark.parametrize("momento", [QUARTA_20H, QUARTA_6H])
    def test_noite_e_madrugada_ficam_em_silencio(self, momento):
        assert deve_notificar_agora(preferencia(), momento) is False

    @pytest.mark.parametrize("momento", [SABADO_10H, DOMINGO_15H])
    def test_fim_de_semana_fica_em_silencio(self, momento):
        assert deve_notificar_agora(preferencia(), momento) is False

    @pytest.mark.parametrize("momento", [QUARTA_20H, QUARTA_6H, SABADO_10H, DOMINGO_15H])
    def test_urgente_atravessa_o_silencio(self, momento):
        assert deve_notificar_agora(preferencia(), momento, urgente=True) is True

    def test_quem_desliga_o_silencio_recebe_de_noite(self):
        assert deve_notificar_agora(preferencia(silencio_noturno=False), QUARTA_20H) is True

    def test_quem_desliga_o_silencio_de_fim_de_semana_recebe_no_sabado(self):
        assert deve_notificar_agora(preferencia(silencio_fim_de_semana=False), SABADO_10H) is True

    def test_janela_que_atravessa_a_meia_noite(self):
        escolha = preferencia(hora_inicio_silencio=22, hora_fim_silencio=6)
        assert dentro_do_silencio_noturno(escolha, datetime(2026, 11, 26, 23, 0)) is True
        assert dentro_do_silencio_noturno(escolha, datetime(2026, 11, 26, 5, 0)) is True
        assert dentro_do_silencio_noturno(escolha, datetime(2026, 11, 26, 7, 0)) is False

    def test_janela_dentro_do_mesmo_dia(self):
        escolha = preferencia(hora_inicio_silencio=13, hora_fim_silencio=15)
        assert dentro_do_silencio_noturno(escolha, datetime(2026, 11, 26, 14, 0)) is True
        assert dentro_do_silencio_noturno(escolha, datetime(2026, 11, 26, 16, 0)) is False

    def test_janela_vazia_nao_silencia(self):
        escolha = preferencia(hora_inicio_silencio=8, hora_fim_silencio=8)
        assert dentro_do_silencio_noturno(escolha, datetime(2026, 11, 26, 8, 0)) is False


class TestCentralDeAvisos:
    def test_mensagem_gera_aviso_para_os_outros(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = next(
            item for item in cliente.get("/conversas").json() if item["titulo"] == "Turma 1º EM 5"
        )
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "reunião amanhã"})
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        avisos = cliente.get("/avisos").json()
        assert len(avisos) == 1
        assert avisos[0]["tipo"] == "mensagem"
        assert avisos[0]["link_json"]["conversa_id"] == turma["id"]
        assert cliente.get("/avisos/contagem").json()["nao_lidos"] == 1

    def test_quem_escreve_nao_recebe_aviso(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = next(
            item for item in cliente.get("/conversas").json() if item["titulo"] == "Turma 1º EM 5"
        )
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "oi"})
        assert cliente.get("/avisos").json() == []

    def test_conversa_silenciada_nao_gera_aviso(self, cliente, escola, banco, equipe):
        entrar(cliente, "especialista@exemplo.test")
        turma = next(
            item for item in cliente.get("/conversas").json() if item["titulo"] == "Turma 1º EM 5"
        )
        cliente.patch(f"/conversas/{turma['id']}", json={"silenciada": True})
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "silêncio"})
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        assert cliente.get("/avisos").json() == []

    def test_comunicado_gera_aviso(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        cliente.post(
            "/comunicados",
            json={
                "titulo": "Conselho de classe",
                "texto": "Na quinta, às 18h.",
                "pede_confirmacao": True,
            },
        )
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        avisos = cliente.get("/avisos").json()
        assert [aviso["tipo"] for aviso in avisos] == ["comunicado"]
        assert avisos[0]["titulo"] == "Conselho de classe"

    def test_lembrete_gera_aviso_so_para_quem_falta(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = cliente.post(
            "/comunicados",
            json={"titulo": "Entrega de notas", "texto": "Até sexta.", "pede_confirmacao": True},
        ).json()
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        cliente.cookies.clear()

        entrar(cliente, "direcao@exemplo.test")
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/lembrete")
        cliente.cookies.clear()

        entrar(cliente, "professor.ef@exemplo.test")
        titulos = [aviso["titulo"] for aviso in cliente.get("/avisos").json()]
        assert "Lembrete: Entrega de notas" in titulos

        cliente.cookies.clear()
        entrar(cliente, "professor.em@exemplo.test")
        titulos = [aviso["titulo"] for aviso in cliente.get("/avisos").json()]
        assert "Lembrete: Entrega de notas" not in titulos

    def test_marcar_aviso_como_lido(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        cliente.post("/comunicados", json={"titulo": "Aviso geral", "texto": "Texto do aviso."})
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        aviso = cliente.get("/avisos").json()[0]
        assert cliente.post(f"/avisos/{aviso['id']}/lido").json()["lido_em"] is not None
        assert cliente.get("/avisos/contagem").json()["nao_lidos"] == 0

    def test_marcar_todos_como_lidos(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        for numero in range(3):
            cliente.post(
                "/comunicados", json={"titulo": f"Aviso {numero}", "texto": "Texto do aviso."}
            )
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        assert cliente.post("/avisos/lidos").json()["marcados"] == 3
        assert cliente.get("/avisos?apenas_nao_lidos=true").json() == []

    def test_aviso_de_outra_pessoa_nao_pode_ser_marcado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        cliente.post("/comunicados", json={"titulo": "Aviso geral", "texto": "Texto do aviso."})
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        aviso = cliente.get("/avisos").json()[0]
        cliente.cookies.clear()

        entrar(cliente, "professor.ef@exemplo.test")
        assert cliente.post(f"/avisos/{aviso['id']}/lido").status_code == 404


class TestInscricaoPush:
    inscricao = {
        "endpoint": "https://push.exemplo.test/aparelho-de-teste-123",
        "chaves": {"p256dh": "chave-publica-ficticia", "auth": "segredo-ficticio"},
        "agente": "Chrome no Android",
    }

    def test_inscrever_aparelho(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.post("/push/inscricoes", json=self.inscricao)
        assert resposta.status_code == 201
        assert resposta.json()["id"]

    def test_inscrever_duas_vezes_nao_duplica(self, cliente, escola, banco, equipe):
        from sqlalchemy import func, select

        from app.modelos import PushInscricao

        entrar(cliente, "professor.em@exemplo.test")
        cliente.post("/push/inscricoes", json=self.inscricao)
        cliente.post("/push/inscricoes", json=self.inscricao)
        assert banco.scalar(select(func.count(PushInscricao.id))) == 1

    def test_cancelar_inscricao(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        cliente.post("/push/inscricoes", json=self.inscricao)
        resposta = cliente.request(
            "DELETE", "/push/inscricoes", params={"endpoint": self.inscricao["endpoint"]}
        )
        assert resposta.json()["removida"] is True

    def test_preferencia_comeca_com_o_padrao_da_escola(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        dados = cliente.get("/push/preferencias").json()
        assert dados["silencio_noturno"] is True
        assert dados["hora_inicio_silencio"] == 19
        assert dados["hora_fim_silencio"] == 7
        assert dados["silencio_fim_de_semana"] is True

    def test_mudar_preferencia(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.put(
            "/push/preferencias", json={"hora_inicio_silencio": 21, "resumo_diario": True}
        )
        assert resposta.status_code == 200
        assert resposta.json()["hora_inicio_silencio"] == 21
        assert resposta.json()["resumo_diario"] is True

    def test_hora_invalida_e_recusada(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        assert (
            cliente.put("/push/preferencias", json={"hora_inicio_silencio": 30}).status_code == 422
        )

    def test_sem_chaves_vapid_o_app_sabe_que_push_esta_desligado(
        self, cliente, escola, banco, equipe
    ):
        entrar(cliente, "professor.em@exemplo.test")
        dados = cliente.get("/push/chave-publica").json()
        assert dados["configurado"] is False


class TestPacoteDoPush:
    def test_formato_que_o_service_worker_entende(self):
        import json

        from app.servicos.push import montar_pacote

        pacote = json.loads(montar_pacote("Comunicado", "Reunião sábado", "/comunicados"))
        notificacao = pacote["notification"]
        assert notificacao["title"] == "Comunicado"
        assert notificacao["body"] == "Reunião sábado"
        assert notificacao["data"]["onActionClick"]["default"]["url"] == "/comunicados"

    def test_urgente_pede_interacao(self):
        import json

        from app.servicos.push import montar_pacote

        pacote = json.loads(montar_pacote("Urgente", "Agora", "/comunicados", urgente=True))
        assert pacote["notification"]["requireInteraction"] is True
        assert pacote["notification"]["renotify"] is True

    def test_acentos_nao_viram_escapes(self):
        from app.servicos.push import montar_pacote

        assert "Reunião" in montar_pacote("Comunicado", "Reunião sábado", "/comunicados")
