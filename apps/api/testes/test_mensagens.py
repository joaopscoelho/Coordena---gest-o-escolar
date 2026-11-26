"""Mensagens: envio, não lidas, recibos e registro sobre aluno (RF06, RF07)."""

from app.modelos import TipoConversa
from testes.conftest import entrar, eventos_do_tipo


def abrir_turma(cliente, titulo: str = "Turma 1º EM 5") -> dict:
    conversas = cliente.get("/conversas").json()
    return next(item for item in conversas if item["titulo"] == titulo)


class TestEnvio:
    def test_enviar_e_ler_mensagem(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)

        resposta = cliente.post(
            f"/conversas/{turma['id']}/mensagens",
            json={"tipo": "texto", "texto": "Bom dia, a prova fica para sexta."},
        )
        assert resposta.status_code == 201, resposta.text
        assert resposta.json()["conteudo_json"]["texto"] == "Bom dia, a prova fica para sexta."

        lista = cliente.get(f"/conversas/{turma['id']}/mensagens").json()
        assert [item["conteudo_json"]["texto"] for item in lista] == [
            "Bom dia, a prova fica para sexta."
        ]
        assert lista[0]["autor"]["email"] == "professor.em@exemplo.test"

    def test_mensagem_vazia_e_recusada(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        resposta = cliente.post(
            f"/conversas/{turma['id']}/mensagens", json={"tipo": "texto", "texto": "   "}
        )
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "conteudo_invalido"

    def test_so_a_direcao_publica_no_canal(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        canal = next(
            item for item in cliente.get("/conversas").json() if item["tipo"] == TipoConversa.CANAL
        )
        resposta = cliente.post(
            f"/conversas/{canal['id']}/mensagens", json={"tipo": "texto", "texto": "posso?"}
        )
        assert resposta.status_code == 403
        assert resposta.json()["detail"]["codigo"] == "so_direcao_publica"

    def test_tipo_de_sistema_nao_pode_vir_do_app(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        turma = abrir_turma(cliente)
        resposta = cliente.post(
            f"/conversas/{turma['id']}/mensagens", json={"tipo": "sistema", "texto": "oi"}
        )
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "tipo_nao_permitido"

    def test_paginacao_das_mensagens(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        for numero in range(1, 6):
            cliente.post(
                f"/conversas/{turma['id']}/mensagens",
                json={"tipo": "texto", "texto": f"mensagem {numero}"},
            )

        pagina = cliente.get(f"/conversas/{turma['id']}/mensagens?limite=2").json()
        assert [item["conteudo_json"]["texto"] for item in pagina] == ["mensagem 4", "mensagem 5"]

        anterior = cliente.get(
            f"/conversas/{turma['id']}/mensagens?limite=2&antes_de={pagina[0]['id']}"
        ).json()
        assert [item["conteudo_json"]["texto"] for item in anterior] == [
            "mensagem 2",
            "mensagem 3",
        ]


class TestNaoLidasERecibos:
    def test_contagem_de_nao_lidas(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "primeira"})
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "segunda"})
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        minha = abrir_turma(cliente)
        assert minha["nao_lidas"] == 2

        assert cliente.post(f"/conversas/{minha['id']}/leitura").json()["marcadas"] == 2
        assert abrir_turma(cliente)["nao_lidas"] == 0

    def test_a_propria_mensagem_nao_conta_como_nao_lida(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "falando sozinho"})
        assert abrir_turma(cliente)["nao_lidas"] == 0

    def test_filtro_de_nao_lidas(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "oi"})
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        apenas = cliente.get("/conversas?nao_lidas=true").json()
        assert [item["titulo"] for item in apenas] == ["Turma 1º EM 5"]

    def test_autor_ve_quantos_leram(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "confere?"})
        minhas = cliente.get(f"/conversas/{turma['id']}/mensagens").json()
        # direção, especialista e secretaria acompanham a turma
        assert minhas[0]["destinatarios"] == 3
        assert minhas[0]["lidas"] == 0
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        cliente.post(f"/conversas/{turma['id']}/leitura")
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        minhas = cliente.get(f"/conversas/{turma['id']}/mensagens").json()
        assert minhas[0]["lidas"] == 1

    def test_quem_nao_escreveu_nao_ve_os_recibos(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "oi"})
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        lista = cliente.get(f"/conversas/{turma['id']}/mensagens").json()
        assert lista[0]["lidas"] is None
        assert lista[0]["destinatarios"] is None


class TestRegistroSobreAluno:
    def criar_aluno(self, cliente, turma_id: int, nome: str = "Ana Ficticia") -> dict:
        return cliente.post(
            "/alunos", json={"matricula": "20260001", "nome": nome, "turma_id": turma_id}
        ).json()

    def test_professor_registra_aluno_da_sua_turma(self, cliente, escola, banco, equipe, turmas):
        entrar(cliente, "direcao@exemplo.test")
        aluno = self.criar_aluno(cliente, turmas[0].id)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        resposta = cliente.post(
            f"/conversas/{turma['id']}/mensagens",
            json={
                "tipo": "registro",
                "aluno_id": aluno["id"],
                "texto": "Liguei para a mãe; ela disse que ele volta amanhã.",
            },
        )
        assert resposta.status_code == 201, resposta.text
        conteudo = resposta.json()["conteudo_json"]
        assert conteudo["aluno_id"] == aluno["id"]
        assert conteudo["aluno_nome"] == "Ana Ficticia"

    def test_professor_nao_registra_aluno_de_outra_turma(
        self, cliente, escola, banco, equipe, turmas
    ):
        entrar(cliente, "direcao@exemplo.test")
        aluno = self.criar_aluno(cliente, turmas[1].id)
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        resposta = cliente.post(
            f"/conversas/{turma['id']}/mensagens",
            json={"tipo": "registro", "aluno_id": aluno["id"], "texto": "tentando"},
        )
        assert resposta.status_code == 422
        assert "turmas" in resposta.json()["detail"]["mensagem"]

    def test_registro_fica_na_auditoria(self, cliente, escola, banco, equipe, turmas):
        from sqlalchemy import select

        from app.modelos import Auditoria

        entrar(cliente, "direcao@exemplo.test")
        aluno = self.criar_aluno(cliente, turmas[0].id)
        turma = abrir_turma(cliente)
        cliente.post(
            f"/conversas/{turma['id']}/mensagens",
            json={"tipo": "registro", "aluno_id": aluno["id"], "texto": "conversei com o pai"},
        )
        registro = banco.scalar(select(Auditoria).where(Auditoria.acao == "registro_sobre_aluno"))
        assert registro is not None
        assert registro.entidade_id == str(aluno["id"])


class TestTempoReal:
    def test_envio_publica_evento_para_os_membros(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "olha o evento"})

        eventos = eventos_do_tipo("mensagem.nova")
        assert eventos
        assert eventos[-1]["conversa_id"] == turma["id"]
        assert "olha o evento" in eventos[-1]["resumo"]

    def test_leitura_publica_evento_de_status(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        turma = abrir_turma(cliente)
        cliente.post(f"/conversas/{turma['id']}/mensagens", json={"texto": "leia isso"})
        cliente.cookies.clear()

        entrar(cliente, "especialista@exemplo.test")
        cliente.post(f"/conversas/{turma['id']}/leitura")

        eventos = eventos_do_tipo("mensagem.status")
        assert eventos
        assert eventos[-1]["situacao"] == "lida"
