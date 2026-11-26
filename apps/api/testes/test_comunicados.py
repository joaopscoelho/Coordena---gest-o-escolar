"""Comunicados oficiais e confirmação de leitura (RF10, RF11)."""

from datetime import date

from testes.conftest import entrar


def publicar(cliente, **extras) -> dict:
    corpo = {
        "titulo": "Reunião de pais",
        "texto": "Sábado, às 9h, no pátio coberto.",
        "pede_confirmacao": True,
    }
    corpo.update(extras)
    resposta = cliente.post("/comunicados", json=corpo)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


class TestPublicacao:
    def test_direcao_publica_comunicado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        dados = publicar(cliente, prazo=date(2026, 12, 10).isoformat())
        assert dados["titulo"] == "Reunião de pais"
        assert dados["prazo"] == "2026-12-10"
        assert dados["total_de_pessoas"] == len(equipe) - 1

    def test_professor_nao_publica(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.post(
            "/comunicados", json={"titulo": "Aviso meu", "texto": "texto qualquer"}
        )
        assert resposta.status_code == 403

    def test_comunicado_aparece_para_a_equipe(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        lista = cliente.get("/comunicados").json()
        assert [item["titulo"] for item in lista] == ["Reunião de pais"]
        assert lista[0]["confirmado"] is False
        assert lista[0]["texto"] == "Sábado, às 9h, no pátio coberto."

    def test_titulo_curto_e_recusado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.post("/comunicados", json={"titulo": "oi", "texto": "muito curto"})
        assert resposta.status_code == 422


class TestConfirmacao:
    def test_confirmar_leitura(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        assert resposta.status_code == 200
        assert resposta.json()["confirmado_em"] is not None
        assert cliente.get("/comunicados").json()[0]["confirmado"] is True

    def test_confirmar_duas_vezes_nao_muda_a_contagem(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        cliente.cookies.clear()

        entrar(cliente, "direcao@exemplo.test")
        leituras = cliente.get(f"/comunicados/{comunicado['mensagem_id']}/leituras").json()
        assert len(leituras["confirmaram"]) == 1

    def test_comunicado_sem_pedido_nao_aceita_confirmacao(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente, pede_confirmacao=False)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        assert resposta.status_code == 422
        assert "confirmação" in resposta.json()["detail"]["mensagem"]


class TestAcompanhamento:
    def test_direcao_ve_quem_confirmou_e_quem_falta(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        cliente.cookies.clear()

        entrar(cliente, "direcao@exemplo.test")
        leituras = cliente.get(f"/comunicados/{comunicado['mensagem_id']}/leituras").json()
        assert [pessoa["nome"] for pessoa in leituras["confirmaram"]] == [
            equipe["professor_em"].nome
        ]
        assert len(leituras["faltam"]) == len(equipe) - 2

    def test_professor_nao_ve_a_lista_de_confirmacoes(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.get(f"/comunicados/{comunicado['mensagem_id']}/leituras")
        assert resposta.status_code == 403

    def test_lembrete_vai_so_para_quem_falta(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/confirmacao")
        cliente.cookies.clear()

        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.post(f"/comunicados/{comunicado['mensagem_id']}/lembrete")
        assert resposta.status_code == 200
        assert resposta.json()["lembrados"] == len(equipe) - 2

    def test_lembrete_registra_a_data(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.post(f"/comunicados/{comunicado['mensagem_id']}/lembrete")
        leituras = cliente.get(f"/comunicados/{comunicado['mensagem_id']}/leituras").json()
        assert all(pessoa["lembrado_em"] is not None for pessoa in leituras["faltam"])

    def test_professor_nao_manda_lembrete(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        comunicado = publicar(cliente)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        assert cliente.post(f"/comunicados/{comunicado['mensagem_id']}/lembrete").status_code == 403
