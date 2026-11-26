"""Conversas: quem participa de quê e como a lista se comporta (RF04, RF05)."""

from sqlalchemy import select

from app.core.perfis import Perfil
from app.modelos import Conversa, ConversaMembro, TipoConversa
from testes.conftest import criar_usuario, entrar


def conversa_do_tipo(conversas: list[dict], tipo: str) -> dict | None:
    return next((item for item in conversas if item["tipo"] == tipo), None)


class TestCanalDeComunicados:
    def test_canal_aparece_sozinho_na_primeira_entrada(self, cliente, escola, banco):
        entrar(cliente, "direcao@exemplo.test")
        conversas = cliente.get("/conversas").json()
        canal = conversa_do_tipo(conversas, TipoConversa.CANAL)
        assert canal is not None
        assert canal["titulo"] == "Comunicados da direção"
        assert canal["so_direcao_publica"] is True

    def test_existe_um_canal_so_para_a_escola(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        cliente.get("/conversas")
        cliente.cookies.clear()
        entrar(cliente, "especialista@exemplo.test")
        cliente.get("/conversas")

        canais = list(banco.scalars(select(Conversa).where(Conversa.tipo == TipoConversa.CANAL)))
        assert len(canais) == 1

    def test_a_equipe_toda_entra_no_canal(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        cliente.get("/conversas")
        canal = banco.scalar(select(Conversa).where(Conversa.tipo == TipoConversa.CANAL))
        membros = list(
            banco.scalars(
                select(ConversaMembro.usuario_id).where(ConversaMembro.conversa_id == canal.id)
            )
        )
        assert len(membros) == len(equipe)

    def test_pendente_fica_fora_do_canal(self, cliente, escola, banco, equipe):
        pendente = criar_usuario(banco, escola, "novo@exemplo.test", Perfil.PENDENTE)
        entrar(cliente, "direcao@exemplo.test")
        cliente.get("/conversas")
        canal = banco.scalar(select(Conversa).where(Conversa.tipo == TipoConversa.CANAL))
        membros = set(
            banco.scalars(
                select(ConversaMembro.usuario_id).where(ConversaMembro.conversa_id == canal.id)
            )
        )
        assert pendente.id not in membros


class TestConversaDaTurma:
    def test_professor_ve_a_conversa_da_sua_turma(self, cliente, escola, banco, equipe, turmas):
        entrar(cliente, "professor.em@exemplo.test")
        conversas = cliente.get("/conversas").json()
        das_turmas = [item for item in conversas if item["tipo"] == TipoConversa.TURMA]
        assert len(das_turmas) == 1
        assert das_turmas[0]["titulo"] == "Turma 1º EM 5"
        assert das_turmas[0]["turma"]["codigo_externo"] == "2079510"

    def test_professor_nao_ve_conversa_de_turma_alheia(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.ef@exemplo.test")
        titulos = [item["titulo"] for item in cliente.get("/conversas").json()]
        assert "Turma 9º EF AF 1" in titulos
        assert "Turma 1º EM 5" not in titulos

    def test_especialista_ve_todas_as_turmas(self, cliente, escola, banco, equipe, turmas):
        entrar(cliente, "especialista@exemplo.test")
        conversas = cliente.get("/conversas").json()
        das_turmas = [item for item in conversas if item["tipo"] == TipoConversa.TURMA]
        assert len(das_turmas) == 2

    def test_nova_turma_ja_nasce_com_conversa(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        cliente.post("/turmas", json={"codigo_turma": "3º EM REG 2 - 2079599"})
        titulos = [item["titulo"] for item in cliente.get("/conversas").json()]
        assert "Turma 3º EM 2" in titulos

    def test_professor_aprovado_depois_entra_na_conversa(
        self, cliente, escola, banco, equipe, turmas
    ):
        novo = criar_usuario(banco, escola, "recem.chegado@exemplo.test", Perfil.PENDENTE)
        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.patch(
            f"/usuarios/{novo.id}",
            json={"perfil": "professor", "turmas": [{"turma_id": turmas[0].id}]},
        )
        assert resposta.status_code == 200
        cliente.cookies.clear()

        entrar(cliente, "recem.chegado@exemplo.test")
        titulos = [item["titulo"] for item in cliente.get("/conversas").json()]
        assert "Turma 1º EM 5" in titulos
        assert "Comunicados da direção" in titulos


class TestGrupoEIndividual:
    def test_direcao_cria_grupo(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.post(
            "/conversas",
            json={
                "tipo": "grupo",
                "nome": "Conselho de classe",
                "membros": [equipe["especialista"].id, equipe["professor_em"].id],
            },
        )
        assert resposta.status_code == 201, resposta.text
        dados = resposta.json()
        assert dados["titulo"] == "Conselho de classe"
        assert len(dados["membros"]) == 3  # os dois convidados e quem criou

    def test_professor_nao_cria_grupo(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        resposta = cliente.post(
            "/conversas", json={"tipo": "grupo", "nome": "Sala dos professores"}
        )
        assert resposta.status_code == 403

    def test_grupo_sem_nome_e_recusado(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.post("/conversas", json={"tipo": "grupo", "membros": []})
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "nome_obrigatorio"

    def test_individual_nao_duplica(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        primeira = cliente.post(
            "/conversas", json={"tipo": "individual", "membros": [equipe["direcao"].id]}
        ).json()
        segunda = cliente.post(
            "/conversas", json={"tipo": "individual", "membros": [equipe["direcao"].id]}
        ).json()
        assert primeira["id"] == segunda["id"]

    def test_individual_mostra_o_nome_da_outra_pessoa(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        conversa = cliente.post(
            "/conversas", json={"tipo": "individual", "membros": [equipe["direcao"].id]}
        ).json()
        assert conversa["titulo"] == equipe["direcao"].nome

    def test_individual_com_pessoa_de_fora_e_recusada(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.post("/conversas", json={"tipo": "individual", "membros": [99999]})
        assert resposta.status_code == 404

    def test_nao_da_para_criar_canal_na_mao(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        resposta = cliente.post("/conversas", json={"tipo": "canal", "nome": "Outro canal"})
        assert resposta.status_code == 422
        assert resposta.json()["detail"]["codigo"] == "tipo_nao_criavel"


class TestAcessoEPreferencias:
    def test_quem_nao_participa_recebe_404(self, cliente, escola, banco, equipe):
        entrar(cliente, "direcao@exemplo.test")
        grupo = cliente.post(
            "/conversas",
            json={
                "tipo": "grupo",
                "nome": "Direção e especialista",
                "membros": [equipe["especialista"].id],
            },
        ).json()
        cliente.cookies.clear()

        entrar(cliente, "professor.em@exemplo.test")
        assert cliente.get(f"/conversas/{grupo['id']}").status_code == 404
        assert cliente.get(f"/conversas/{grupo['id']}/mensagens").status_code == 404

    def test_fixar_e_silenciar_valem_por_pessoa(self, cliente, escola, banco, equipe):
        entrar(cliente, "professor.em@exemplo.test")
        conversas = cliente.get("/conversas").json()
        canal = conversa_do_tipo(conversas, TipoConversa.CANAL)

        resposta = cliente.patch(
            f"/conversas/{canal['id']}", json={"fixada": True, "silenciada": True}
        )
        assert resposta.status_code == 200
        assert resposta.json()["fixada"] is True
        cliente.cookies.clear()

        entrar(cliente, "professor.ef@exemplo.test")
        outro = conversa_do_tipo(cliente.get("/conversas").json(), TipoConversa.CANAL)
        assert outro["fixada"] is False

    def test_fixada_sobe_na_lista(self, cliente, escola, banco, equipe, turmas):
        entrar(cliente, "especialista@exemplo.test")
        conversas = cliente.get("/conversas").json()
        ultima = conversas[-1]
        cliente.patch(f"/conversas/{ultima['id']}", json={"fixada": True})
        assert cliente.get("/conversas").json()[0]["id"] == ultima["id"]

    def test_busca_por_titulo(self, cliente, escola, banco, equipe, turmas):
        entrar(cliente, "especialista@exemplo.test")
        resultado = cliente.get("/conversas?q=9º EF").json()
        assert [item["titulo"] for item in resultado] == ["Turma 9º EF AF 1"]

    def test_filtro_por_tipo(self, cliente, escola, banco, equipe, turmas):
        entrar(cliente, "especialista@exemplo.test")
        resultado = cliente.get("/conversas?tipo=turma").json()
        assert len(resultado) == 2
        assert {item["tipo"] for item in resultado} == {TipoConversa.TURMA}
