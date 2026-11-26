"""Canal de tempo real: autenticação e entrega de eventos (RF07)."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from testes.conftest import entrar, token_de


def turma_do_professor(cliente) -> dict:
    return next(
        item for item in cliente.get("/conversas").json() if item["titulo"] == "Turma 1º EM 5"
    )


def test_websocket_sem_sessao_e_recusado(cliente, escola, banco, equipe):
    with pytest.raises(WebSocketDisconnect) as erro, cliente.websocket_connect("/ws"):
        pass
    assert erro.value.code == 4401


def test_websocket_aceita_quem_tem_sessao(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    with cliente.websocket_connect("/ws") as canal:
        primeiro = canal.receive_json()
    assert primeiro["evento"] == "conectado"
    assert primeiro["dados"]["usuario_id"] == equipe["professor_em"].id


def test_usuario_pendente_nao_entra_no_canal(cliente, escola, banco):
    cliente.post("/auth/google", json={"credencial": token_de("pendente@exemplo.test")})
    with pytest.raises(WebSocketDisconnect) as erro, cliente.websocket_connect("/ws"):
        pass
    assert erro.value.code == 4401


def test_mensagem_chega_pelo_websocket(cliente, escola, banco, equipe):
    """Quem está com o app aberto recebe a mensagem sem recarregar a tela."""
    entrar(cliente, "especialista@exemplo.test")
    turma = turma_do_professor(cliente)

    with cliente.websocket_connect("/ws") as canal:
        assert canal.receive_json()["evento"] == "conectado"

        # A direção publica enquanto o especialista está conectado.
        outro = TestClient(app)
        entrar(outro, "professor.em@exemplo.test")
        outro.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "chegou pelo websocket"})

        recebido = canal.receive_json()

    assert recebido["evento"] == "mensagem.nova"
    assert recebido["dados"]["conversa_id"] == turma["id"]
    assert "chegou pelo websocket" in recebido["dados"]["resumo"]


def test_digitando_vai_para_os_outros_da_conversa(cliente, escola, banco, equipe):
    entrar(cliente, "especialista@exemplo.test")
    turma = turma_do_professor(cliente)

    with cliente.websocket_connect("/ws") as canal:
        canal.receive_json()

        outro = TestClient(app)
        entrar(outro, "professor.em@exemplo.test")
        with outro.websocket_connect("/ws") as canal_do_outro:
            canal_do_outro.receive_json()
            canal_do_outro.send_json({"evento": "digitando", "conversa_id": turma["id"]})
            recebido = canal.receive_json()

    assert recebido["evento"] == "digitando"
    assert recebido["dados"]["usuario_id"] == equipe["professor_em"].id
    assert recebido["dados"]["conversa_id"] == turma["id"]


def test_digitando_nao_vaza_para_quem_nao_participa(cliente, escola, banco, equipe):
    """A direção cria um grupo sem o professor; o professor não recebe o digitando."""
    entrar(cliente, "direcao@exemplo.test")
    grupo = cliente.post(
        "/conversas",
        json={
            "tipo": "grupo",
            "nome": "Só a direção e a secretaria",
            "membros": [equipe["secretaria"].id],
        },
    ).json()

    outro = TestClient(app)
    entrar(outro, "professor.em@exemplo.test")
    with outro.websocket_connect("/ws") as canal_do_professor:
        canal_do_professor.receive_json()

        with cliente.websocket_connect("/ws") as canal_da_direcao:
            canal_da_direcao.receive_json()
            # O professor tenta dizer que está digitando numa conversa que não é dele.
            canal_do_professor.send_json({"evento": "digitando", "conversa_id": grupo["id"]})
            canal_do_professor.send_json({"evento": "digitando", "conversa_id": grupo["id"]})

        # Nada chegou para a direção: a fila do professor não alcança o grupo.
        from app.tempo_real import tempo_real

        eventos = [
            item
            for item in tempo_real.ultimos_eventos
            if item["evento"] == "digitando" and item["dados"]["conversa_id"] == grupo["id"]
        ]
        assert eventos == []
