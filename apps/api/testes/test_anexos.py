"""Anexo do aparelho: validação, envio na conversa e acesso (RF06)."""

from testes.conftest import entrar

FOTO = b"\x89PNG\r\n\x1a\n" + b"0" * 2048


def turma_do_professor(cliente) -> dict:
    return next(
        item for item in cliente.get("/conversas").json() if item["titulo"] == "Turma 1º EM 5"
    )


def enviar_anexo(cliente, nome="caderno.png", tipo="image/png", conteudo=FOTO):
    return cliente.post("/anexos", files={"arquivo": (nome, conteudo, tipo)})


def test_enviar_foto_e_mandar_na_conversa(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    resposta = enviar_anexo(cliente)
    assert resposta.status_code == 201, resposta.text
    anexo = resposta.json()
    assert anexo["nome"] == "caderno.png"
    assert anexo["tamanho"] == len(FOTO)

    turma = turma_do_professor(cliente)
    mensagem = cliente.post(
        f"/conversas/{turma['id']}/mensagens",
        json={"tipo": "anexo", "anexo_id": anexo["id"], "texto": "foto do caderno"},
    )
    assert mensagem.status_code == 201, mensagem.text
    conteudo = mensagem.json()["conteudo_json"]
    assert conteudo["anexo_id"] == anexo["id"]
    assert conteudo["nome"] == "caderno.png"


def test_tipo_de_arquivo_nao_aceito(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    resposta = enviar_anexo(
        cliente, nome="script.sh", tipo="application/x-sh", conteudo=b"rm -rf /"
    )
    assert resposta.status_code == 415
    assert resposta.json()["detail"]["codigo"] == "tipo_nao_aceito"


def test_arquivo_grande_e_recusado(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    grande = b"0" * (2 * 1024 * 1024)  # 2 MB, acima do limite de 1 MB dos testes
    resposta = enviar_anexo(cliente, nome="video.png", conteudo=grande)
    assert resposta.status_code == 413
    assert "1 MB" in resposta.json()["detail"]["mensagem"]


def test_anexo_nao_pode_ir_em_duas_mensagens(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    anexo = enviar_anexo(cliente).json()
    turma = turma_do_professor(cliente)
    corpo = {"tipo": "anexo", "anexo_id": anexo["id"]}
    assert cliente.post(f"/conversas/{turma['id']}/mensagens", json=corpo).status_code == 201
    repetida = cliente.post(f"/conversas/{turma['id']}/mensagens", json=corpo)
    assert repetida.status_code == 422
    assert "outra mensagem" in repetida.json()["detail"]["mensagem"]


def test_anexo_de_outra_pessoa_nao_pode_ser_enviado(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    anexo = enviar_anexo(cliente).json()
    cliente.cookies.clear()

    entrar(cliente, "professor.ef@exemplo.test")
    turma = next(
        item for item in cliente.get("/conversas").json() if item["titulo"] == "Turma 9º EF AF 1"
    )
    resposta = cliente.post(
        f"/conversas/{turma['id']}/mensagens", json={"tipo": "anexo", "anexo_id": anexo["id"]}
    )
    assert resposta.status_code == 422
    assert "outra pessoa" in resposta.json()["detail"]["mensagem"]


def test_membro_da_conversa_baixa_o_anexo(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    anexo = enviar_anexo(cliente).json()
    turma = turma_do_professor(cliente)
    cliente.post(
        f"/conversas/{turma['id']}/mensagens", json={"tipo": "anexo", "anexo_id": anexo["id"]}
    )
    cliente.cookies.clear()

    entrar(cliente, "especialista@exemplo.test")
    resposta = cliente.get(f"/anexos/{anexo['id']}")
    assert resposta.status_code == 200
    assert resposta.content == FOTO
    assert resposta.headers["content-type"] == "image/png"


def test_quem_nao_participa_nao_baixa(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    anexo = enviar_anexo(cliente).json()
    turma = turma_do_professor(cliente)
    cliente.post(
        f"/conversas/{turma['id']}/mensagens", json={"tipo": "anexo", "anexo_id": anexo["id"]}
    )
    cliente.cookies.clear()

    entrar(cliente, "professor.ef@exemplo.test")
    assert cliente.get(f"/anexos/{anexo['id']}").status_code == 403


def test_anexo_ainda_nao_enviado_e_privado(cliente, escola, banco, equipe):
    entrar(cliente, "professor.em@exemplo.test")
    anexo = enviar_anexo(cliente).json()
    cliente.cookies.clear()

    entrar(cliente, "especialista@exemplo.test")
    assert cliente.get(f"/anexos/{anexo['id']}").status_code == 404
