"""Dados fictícios para desenvolvimento e para a demonstração.

LGPD: nenhum dado real de aluno ou de servidor entra no repositório, nos testes
ou em ambiente de demonstração (escopo, seção 10). Tudo aqui é inventado, com
nomes montados a partir de listas fixas.

    python -m app.semear

A frequência não é escrita direto no banco: o semeador monta uma planilha em
memória e passa pelo mesmo caminho de importação que a secretaria usaria, para
que a demonstração mostre o fluxo de verdade, com histórico e procedência.
"""

import io
import random
import sys
from datetime import date, timedelta

from openpyxl import Workbook
from sqlalchemy import select

from app.core import senha as cofre
from app.modelos.arquivo import (
    AlvoDaPermissao,
    Arquivo,
    PapelNoArquivo,
    PermissaoDeArquivo,
    TipoDeArquivo,
)
from app.core.perfis import Perfil
from app.core.tempo import agora_utc
from app.db.base import Base
from app.db.sessao import obter_engine, obter_fabrica
from app.modelos import (
    Aluno,
    Escola,
    Turma,
    Usuario,
    UsuarioTurma,
)
from app.modelos.calendario import PublicoDoEvento, TipoDeDia, TipoDeEvento
from app.modelos.frequencia import ResultadoBuscaAtiva, TipoImportacao
from app.servicos import busca_ativa as servico_de_busca
from app.servicos import calendario as servico_de_calendario
from app.servicos import comunicados as servico_de_comunicados
from app.servicos import conversas as servico_de_conversas
from app.servicos import importacao as servico_de_importacao
from app.servicos import mensagens as servico_de_mensagens
from app.servicos.turma_codigo import ler_codigo_de_turma

ALEATORIO = random.Random(2026)

TURMAS = [
    ("1º EM REG 5 - 2079510", 28),
    ("2º EM REG 1 - 2079511", 26),
    ("3º EM REG 2 - 2079512", 24),
    ("9º EF AF REG 1 - 2084339", 25),
    ("8º EF AF REG 2 - 2084340", 23),
]

#: Senha das contas fictícias. Serve para demonstrar o produto numa instalação
#: de teste; numa escola de verdade a direção define a senha de cada pessoa.
SENHA_DEMONSTRACAO = "coordena-escola-2026"

EQUIPE = [
    ("direcao@exemplo.test", "Marina Fictícia da Silva", Perfil.DIRECAO, []),
    ("vice@exemplo.test", "Antônio Suposto Dias", Perfil.DIRECAO, []),
    ("especialista@exemplo.test", "Rui Imaginário Costa", Perfil.ESPECIALISTA, []),
    ("secretaria@exemplo.test", "Dora Fantasia Lopes", Perfil.SECRETARIA, []),
    ("matematica@exemplo.test", "Paulo Inventado Rocha", Perfil.PROFESSOR, [0, 1]),
    ("portugues@exemplo.test", "Lia Suposta Andrade", Perfil.PROFESSOR, [0, 3]),
    ("ciencias@exemplo.test", "Carlos Hipotético Melo", Perfil.PROFESSOR, [3, 4]),
    ("historia@exemplo.test", "Bia Ficcional Nunes", Perfil.PROFESSOR, [1, 2]),
    ("pendente@exemplo.test", "Quem Acabou de Chegar", Perfil.PENDENTE, []),
]

DISCIPLINAS = {
    "matematica@exemplo.test": "Matemática",
    "portugues@exemplo.test": "Língua Portuguesa",
    "ciencias@exemplo.test": "Ciências",
    "historia@exemplo.test": "História",
}

PRIMEIROS = [
    "Ana",
    "Bruno",
    "Clara",
    "Davi",
    "Elisa",
    "Felipe",
    "Gabriela",
    "Heitor",
    "Isis",
    "João",
    "Kelly",
    "Lucas",
    "Maya",
    "Nina",
    "Otávio",
    "Pedro",
    "Rafaela",
    "Sofia",
    "Téo",
    "Vitória",
    "Alice",
    "Benício",
    "Cecília",
    "Daniel",
    "Eduarda",
    "Fernando",
    "Giovana",
    "Henrique",
    "Iara",
    "Júlia",
    "Kauã",
    "Letícia",
    "Miguel",
    "Natália",
    "Olívia",
    "Pietra",
    "Rafael",
    "Samuel",
    "Tiago",
    "Valentina",
]
SOBRENOMES = [
    "Ficticia",
    "Exemplo",
    "Amostra",
    "Modelo",
    "Rascunho",
    "Suposta",
    "Imaginária",
    "Hipotética",
    "Inventada",
    "Fantasia",
]


def _nome_ficticio(usados: set[str]) -> str:
    for _ in range(200):
        nome = f"{ALEATORIO.choice(PRIMEIROS)} {ALEATORIO.choice(SOBRENOMES)}"
        if nome not in usados:
            usados.add(nome)
            return nome
    nome = f"{ALEATORIO.choice(PRIMEIROS)} {ALEATORIO.choice(SOBRENOMES)} {len(usados)}"
    usados.add(nome)
    return nome


def _perfil_de_faltas(dias_letivos: int) -> tuple[int, int, int]:
    """Faltas no ano, no mês e seguidas, numa distribuição parecida com a real.

    A maioria vem quase sempre; uma minoria preocupa. Os números são sorteados
    de propósito para a demonstração mostrar os cinco tipos de alerta.
    """
    sorte = ALEATORIO.random()
    if sorte < 0.55:  # frequência tranquila, bem abaixo do limite legal
        faltas = ALEATORIO.randint(0, int(dias_letivos * 0.05))
        seguidas = ALEATORIO.randint(0, 1)
    elif sorte < 0.74:  # chega perto dos 7,5% que acionam o Conselho Tutelar
        faltas = ALEATORIO.randint(int(dias_letivos * 0.055), int(dias_letivos * 0.09))
        seguidas = ALEATORIO.randint(0, 3)
    elif sorte < 0.88:  # passou dos 7,5%, mas ainda está acima dos 75%
        faltas = ALEATORIO.randint(int(dias_letivos * 0.105), int(dias_letivos * 0.23))
        seguidas = ALEATORIO.randint(0, 4)
    elif sorte < 0.96:  # risco de reprovação
        faltas = ALEATORIO.randint(int(dias_letivos * 0.26), int(dias_letivos * 0.38))
        seguidas = ALEATORIO.randint(2, 6)
    else:  # parou de vir
        faltas = ALEATORIO.randint(int(dias_letivos * 0.40), int(dias_letivos * 0.55))
        seguidas = ALEATORIO.randint(6, 15)
    faltas_no_mes = min(ALEATORIO.randint(0, 8), faltas)
    return faltas, faltas_no_mes, seguidas


def _planilha_de_frequencia(
    alunos_por_turma: dict[str, list[tuple[str, str]]], dias_letivos: int, dias_do_mes: int
) -> bytes:
    """Monta o relatório completo, uma aba por turma, como a escola exporta."""
    livro = Workbook()
    livro.remove(livro.active)
    for codigo_da_turma, alunos in alunos_por_turma.items():
        lida = ler_codigo_de_turma(codigo_da_turma)
        aba = livro.create_sheet(lida.nome_exibicao[:31])
        aba.append([f"Relatório de frequência — {lida.nome_exibicao}"])
        aba.append([])
        aba.append(
            [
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
                "Pé-de-Meia",
            ]
        )
        for matricula, nome in alunos:
            faltas, faltas_mes, seguidas = _perfil_de_faltas(dias_letivos)
            justificadas = min(ALEATORIO.randint(0, 4), faltas)
            media = round(ALEATORIO.uniform(45, 95), 1)
            aba.append(
                [
                    matricula,
                    nome,
                    codigo_da_turma,
                    dias_letivos,
                    faltas,
                    justificadas,
                    dias_do_mes,
                    faltas_mes,
                    seguidas,
                    media,
                    "Sim" if ALEATORIO.random() < 0.55 else "Não",
                ]
            )
    memoria = io.BytesIO()
    livro.save(memoria)
    return memoria.getvalue()


def semear_arquivos(sessao, escola, usuarios, turmas) -> None:
    """Pastas do Drive compartilhado da escola, com os compartilhamentos reais.

    Os compartilhamentos é que fazem a aba Arquivos contar a história do produto:
    o professor não enxerga a pasta da direção, enxerga a lista da sua turma, e
    esbarra num cadeado na pasta de atestados — que é dado de saúde de menor e
    fica com a secretaria e a direção (LGPD, e seção 9 do escopo).
    """
    direcao = usuarios["direcao@exemplo.test"]
    vice = usuarios["vice@exemplo.test"]
    especialista = usuarios["especialista@exemplo.test"]
    secretaria = usuarios["secretaria@exemplo.test"]

    def pasta(nome, dentro_de=None, ordem=0, permissoes=(), herda=True):
        item = Arquivo(
            escola_id=escola.id,
            pasta_id=dentro_de.id if dentro_de else None,
            nome=nome,
            tipo=TipoDeArquivo.PASTA,
            ordem=ordem,
            herda_permissao=herda,
        )
        sessao.add(item)
        sessao.flush()
        for permissao in permissoes:
            permissao.arquivo_id = item.id
            sessao.add(permissao)
        sessao.flush()
        return item

    def arquivo(nome, tipo, dentro_de, por, dias_atras, ordem=0, permissoes=()):
        item = Arquivo(
            escola_id=escola.id,
            pasta_id=dentro_de.id,
            nome=nome,
            tipo=tipo,
            ordem=ordem,
            atualizado_por_id=por.id,
            atualizado_em=agora_utc() - timedelta(days=dias_atras),
        )
        sessao.add(item)
        sessao.flush()
        for permissao in permissoes:
            permissao.arquivo_id = item.id
            sessao.add(permissao)
        sessao.flush()
        return item

    def de(pessoa, papel=PapelNoArquivo.EDITOR):
        return PermissaoDeArquivo(alvo=AlvoDaPermissao.PESSOA, pessoa_id=pessoa.id, papel=papel)

    def para_o_perfil(perfil, papel=PapelNoArquivo.LEITOR):
        return PermissaoDeArquivo(alvo=AlvoDaPermissao.PERFIL, perfil=str(perfil), papel=papel)

    def para_a_turma(turma, papel=PapelNoArquivo.EDITOR):
        return PermissaoDeArquivo(alvo=AlvoDaPermissao.TURMA, turma_id=turma.id, papel=papel)

    def para_a_equipe(papel=PapelNoArquivo.LEITOR):
        return PermissaoDeArquivo(alvo=AlvoDaPermissao.EQUIPE, papel=papel)

    raiz = pasta(f"Drive da {escola.nome}")

    # 01 Direção: só a direção.
    direcao_pasta = pasta("01 Direção", raiz, 1, [de(direcao), de(vice)])
    atas = pasta("Atas do Colegiado", direcao_pasta, 1)
    arquivo("Ata do Colegiado - novembro.docx", TipoDeArquivo.DOCUMENTO, atas, direcao, 1)
    arquivo("Ata do Colegiado - outubro.docx", TipoDeArquivo.DOCUMENTO, atas, direcao, 30, 1)
    arquivo(
        "Caixa Escolar 2026 - prestação de contas.xlsx",
        TipoDeArquivo.PLANILHA, direcao_pasta, direcao, 6, 2,
    )
    arquivo("Plano de gestão 2026.pdf", TipoDeArquivo.PDF, direcao_pasta, direcao, 120, 3)

    # 02 Secretaria: a equipe lê a pasta, mas os atestados ficam restritos.
    sec = pasta(
        "02 Secretaria", raiz, 2,
        [de(direcao), de(secretaria), para_a_equipe(PapelNoArquivo.LEITOR)],
    )
    listas = pasta("Listas de turma", sec, 1)
    for indice, turma in enumerate(turmas):
        arquivo(
            f"Lista {turma.nome_exibicao}.pdf",
            TipoDeArquivo.PDF, listas, secretaria, 40 - indice, indice,
        )
    exportacoes = pasta("Exportações do SIMADE e do DED+", sec, 2)
    arquivo(
        "Relatório de frequência por turma.xlsx",
        TipoDeArquivo.PLANILHA, exportacoes, secretaria, 0,
    )
    # Dado de saúde de menor: fora do alcance de quem não precisa dele.
    atestados = pasta(
        "Atestados e justificativas 2026", sec, 3,
        herda=False,
        permissoes=[
            PermissaoDeArquivo(alvo=AlvoDaPermissao.PESSOA, pessoa_id=direcao.id,
                               papel=PapelNoArquivo.EDITOR),
            PermissaoDeArquivo(alvo=AlvoDaPermissao.PESSOA, pessoa_id=secretaria.id,
                               papel=PapelNoArquivo.EDITOR),
            PermissaoDeArquivo(alvo=AlvoDaPermissao.PESSOA, pessoa_id=especialista.id,
                               papel=PapelNoArquivo.LEITOR),
        ],
    )
    arquivo("Atestados - novembro.pdf", TipoDeArquivo.PDF, atestados, secretaria, 0)
    arquivo("Atestados - outubro.pdf", TipoDeArquivo.PDF, atestados, secretaria, 31, 1)
    arquivo(
        "Modelo de declaração de vínculo.docx", TipoDeArquivo.DOCUMENTO, sec, secretaria, 90, 4
    )

    # 03 Pedagógico: a direção e a especialista editam, os professores leem.
    pedagogico = pasta(
        "03 Pedagógico", raiz, 3,
        [de(direcao), de(especialista), para_o_perfil(Perfil.PROFESSOR)],
    )
    arquivo(
        "Plano de Intervenção Pedagógica 2026.docx",
        TipoDeArquivo.DOCUMENTO, pedagogico, especialista, 12,
    )
    arquivo("Calendário escolar 2026.pdf", TipoDeArquivo.PDF, pedagogico, especialista, 200, 1)
    arquivo(
        "Modelo de plano de aula.docx", TipoDeArquivo.DOCUMENTO, pedagogico, especialista, 150, 2
    )

    # 04 Turmas: cada professor edita a pasta das turmas em que leciona.
    turmas_pasta = pasta("04 Turmas", raiz, 4, [de(direcao), de(especialista)])
    for indice, turma in enumerate(turmas):
        da_turma = pasta(turma.nome_exibicao, turmas_pasta, indice, [para_a_turma(turma)])
        arquivo(
            f"Notas do 3º trimestre - {turma.nome_exibicao}.xlsx",
            TipoDeArquivo.PLANILHA, da_turma, especialista, 3,
        )
        avaliacoes = pasta("Avaliações", da_turma, 1)
        arquivo(
            f"Prova do 3º trimestre - {turma.nome_exibicao}.pdf",
            TipoDeArquivo.PDF, avaliacoes, especialista, 9,
        )

    # 05 Comunicados: a direção publica, a equipe lê.
    comunicados_pasta = pasta("05 Comunicados", raiz, 5, [de(direcao), para_a_equipe()])
    arquivo(
        "Comunicado 14-2026 - Conselho de classe.pdf",
        TipoDeArquivo.PDF, comunicados_pasta, direcao, 1,
    )
    arquivo("Regimento escolar.pdf", TipoDeArquivo.PDF, comunicados_pasta, direcao, 300, 1)

    # 06 Reuniões: a equipe inteira escreve.
    reunioes = pasta("06 Reuniões", raiz, 6, [para_a_equipe(PapelNoArquivo.EDITOR)])
    arquivo(
        "Pauta da reunião pedagógica.docx", TipoDeArquivo.DOCUMENTO, reunioes, especialista, 1
    )
    arquivo(
        "Registro das reuniões 2026.docx", TipoDeArquivo.DOCUMENTO, reunioes, especialista, 8, 1
    )

    sessao.flush()


def semear() -> None:  # noqa: PLR0915
    Base.metadata.create_all(obter_engine())
    sessao = obter_fabrica()()

    escola = sessao.scalar(select(Escola).limit(1))
    if escola is None:
        escola = Escola(
            nome="Escola Estadual Fictícia de Minas",
            codigo_inep="31000000",
            dominio_google="exemplo.test",
            config_json={"dias_busca_ativa": 5, "media_minima": 60},
        )
        sessao.add(escola)
        sessao.flush()

    if sessao.scalar(select(Aluno).limit(1)) is not None:
        print("Já existem dados. Apague o banco antes de semear de novo.", file=sys.stderr)
        print(
            "Se o que falta é só a senha de acesso, nada precisa ser apagado:\n"
            "  python -m app.contas listar\n"
            "  python -m app.contas senha --todos uma-senha-boa",
            file=sys.stderr,
        )
        sessao.close()
        return

    # ------------------------------------------------------------- turmas
    turmas: list[Turma] = []
    for codigo, _ in TURMAS:
        lida = ler_codigo_de_turma(codigo)
        turma = Turma(
            escola_id=escola.id,
            codigo_externo=lida.codigo_externo,
            serie=lida.serie,
            etapa=lida.etapa,
            numero=lida.numero,
            nome_exibicao=lida.nome_exibicao,
            ano_letivo=2026,
        )
        sessao.add(turma)
        turmas.append(turma)
    sessao.flush()

    # ------------------------------------------------------------- equipe
    usuarios: dict[str, Usuario] = {}
    for email, nome, perfil, indices in EQUIPE:
        usuario = Usuario(
            escola_id=escola.id,
            email=email,
            nome=nome,
            perfil=perfil,
            google_sub=f"ficticio-{email}",
            senha_hash=cofre.criar_hash(SENHA_DEMONSTRACAO),
            senha_definida_em=agora_utc(),
            aprovado_em=agora_utc() if perfil != Perfil.PENDENTE else None,
        )
        sessao.add(usuario)
        sessao.flush()
        usuarios[email] = usuario
        for indice in indices:
            sessao.add(
                UsuarioTurma(
                    usuario_id=usuario.id,
                    turma_id=turmas[indice].id,
                    disciplina=DISCIPLINAS.get(email, ""),
                )
            )
    sessao.flush()

    direcao = usuarios["direcao@exemplo.test"]
    especialista = usuarios["especialista@exemplo.test"]
    secretaria = usuarios["secretaria@exemplo.test"]

    # ------------------------------------------------------------- conversas
    for usuario in usuarios.values():
        servico_de_conversas.sincronizar_conversas(sessao, usuario)
    sessao.flush()

    # ------------------------------------------------------------- arquivos
    semear_arquivos(sessao, escola, usuarios, turmas)

    # ------------------------------------------------------------- calendário
    # Calendário 2026 da rede (RN09): início 4/2, recessos em julho e outubro,
    # fim 18/12, modelo trimestral.
    calendario = servico_de_calendario.criar(
        sessao,
        escola,
        ano=2026,
        inicio=date(2026, 2, 4),
        fim=date(2026, 12, 18),
        periodos=[
            {"nome": "1º trimestre", "inicio": date(2026, 2, 4), "fim": date(2026, 5, 15)},
            {"nome": "2º trimestre", "inicio": date(2026, 5, 18), "fim": date(2026, 9, 4)},
            {"nome": "3º trimestre", "inicio": date(2026, 9, 8), "fim": date(2026, 12, 18)},
        ],
    )
    for inicio, fim, nome, tipo in (
        (date(2026, 2, 16), date(2026, 2, 17), "Carnaval", TipoDeDia.FERIADO),
        (date(2026, 4, 3), date(2026, 4, 3), "Sexta-feira Santa", TipoDeDia.FERIADO),
        (date(2026, 4, 21), date(2026, 4, 21), "Tiradentes", TipoDeDia.FERIADO),
        (date(2026, 5, 1), date(2026, 5, 1), "Dia do Trabalho", TipoDeDia.FERIADO),
        (date(2026, 6, 4), date(2026, 6, 4), "Corpus Christi", TipoDeDia.FERIADO),
        (date(2026, 7, 20), date(2026, 7, 31), "Recesso de julho", TipoDeDia.RECESSO),
        (date(2026, 9, 7), date(2026, 9, 7), "Independência", TipoDeDia.FERIADO),
        (date(2026, 10, 13), date(2026, 10, 16), "Recesso de outubro", TipoDeDia.RECESSO),
        (date(2026, 11, 2), date(2026, 11, 2), "Finados", TipoDeDia.FERIADO),
        (date(2026, 11, 20), date(2026, 11, 20), "Consciência Negra", TipoDeDia.FERIADO),
        (date(2026, 3, 14), date(2026, 3, 14), "Sábado letivo", TipoDeDia.SABADO_LETIVO),
        (date(2026, 8, 15), date(2026, 8, 15), "Sábado letivo", TipoDeDia.SABADO_LETIVO),
    ):
        servico_de_calendario.marcar_dia(
            sessao, calendario, inicio=inicio, fim=fim, nome=nome, tipo=tipo
        )
    sessao.flush()

    # ------------------------------------------------------------- frequência
    usados: set[str] = set()
    matricula = 20260001
    alunos_por_turma: dict[str, list[tuple[str, str]]] = {}
    for (codigo, quantidade), _turma in zip(TURMAS, turmas, strict=True):
        lista = []
        for _ in range(quantidade):
            lista.append((str(matricula), _nome_ficticio(usados)))
            matricula += 1
        alunos_por_turma[codigo] = lista

    hoje = date(2026, 11, 27)
    # Duas importações, para a ficha do aluno ter evolução.
    periodos = ((160, 20, hoje - timedelta(days=30)), (180, 20, hoje))
    for dias_letivos, dias_do_mes, quando in periodos:
        conteudo = _planilha_de_frequencia(alunos_por_turma, dias_letivos, dias_do_mes)
        previa, mapa, abas = servico_de_importacao.preparar_previa(
            sessao,
            escola,
            tipo=TipoImportacao.COMPLETO,
            arquivo_nome=f"frequencia-{quando:%Y-%m-%d}.xlsx",
            conteudo=conteudo,
            usuario_id=secretaria.id,
        )
        servico_de_importacao.aplicar(sessao, escola, previa.importacao, previa.linhas, mapa)
        sessao.flush()

    # ------------------------------------------------------------- busca ativa
    from app.modelos.calendario import FaltaJustificada
    from app.modelos.frequencia import Alerta, FrequenciaSnapshot, TipoAlerta

    candidatos = list(
        sessao.scalars(
            select(Aluno)
            .join(Alerta, Alerta.aluno_id == Aluno.id)
            .where(Alerta.tipo == TipoAlerta.BUSCA_ATIVA, Alerta.resolvido_em.is_(None))
            .limit(4)
        )
    )
    for posicao, aluno in enumerate(candidatos):
        busca = servico_de_busca.abrir(
            sessao, aluno, especialista, motivo="Faltas seguidas sem justificativa"
        )
        if posicao == 0:
            servico_de_busca.registrar_contato(
                sessao,
                busca,
                especialista,
                texto="Liguei para a mãe. Ela disse que o ônibus escolar mudou de horário.",
            )
        if posicao == 1:
            servico_de_busca.registrar_contato(
                sessao, busca, especialista, texto="Sem resposta nos dois telefones da ficha."
            )
            servico_de_busca.encerrar(
                sessao,
                busca,
                especialista,
                resultado=ResultadoBuscaAtiva.CONSELHO_TUTELAR,
                observacao="Sem contato com a família; o caso vai para o Conselho Tutelar.",
            )

    # Um caso que terminou bem, para a demonstração mostrar o ciclo inteiro. Precisa
    # ser alguém cujos números de hoje estejam bons, senão a história não fecha.
    recuperado = sessao.scalar(
        select(Aluno)
        .join(FrequenciaSnapshot, FrequenciaSnapshot.aluno_id == Aluno.id)
        .where(
            FrequenciaSnapshot.percentual_presenca > 0.9,
            FrequenciaSnapshot.faltas_seguidas == 0,
            Aluno.id.not_in([aluno.id for aluno in candidatos]),
        )
        .limit(1)
    )
    if recuperado is not None:
        busca = servico_de_busca.abrir(
            sessao, recuperado, especialista, motivo="Três dias seguidos sem vir, em setembro"
        )
        servico_de_busca.registrar_contato(
            sessao,
            busca,
            especialista,
            texto="Falei com o pai; o aluno estava doente, com atestado.",
        )
        servico_de_busca.encerrar(
            sessao,
            busca,
            especialista,
            resultado=ResultadoBuscaAtiva.RETORNOU,
            observacao="Voltou às aulas e está frequentando normalmente.",
        )
    sessao.flush()

    # ------------------------------------------------------------- comunicados
    servico_de_comunicados.publicar(
        sessao,
        direcao,
        titulo="Conselho de classe do 3º trimestre",
        texto=(
            "Quinta-feira, 3 de dezembro, às 18h, na sala dos professores.\n"
            "Tragam o fechamento das notas e a lista de alunos em recuperação."
        ),
        prazo=date(2026, 12, 3),
        pede_confirmacao=True,
    )
    servico_de_comunicados.publicar(
        sessao,
        direcao,
        titulo="Entrega dos diários até sexta",
        texto="Os diários do trimestre precisam estar fechados no DED+ até sexta, às 18h.",
        prazo=date(2026, 12, 4),
        pede_confirmacao=True,
        urgente=True,
    )
    sessao.flush()

    # ------------------------------------------------------------- eventos
    for titulo, quando, tipo, publico in (
        (
            "Conselho de classe do 3º trimestre",
            date(2026, 12, 3),
            TipoDeEvento.CONSELHO_DE_CLASSE,
            PublicoDoEvento.EQUIPE,
        ),
        (
            "Entrega dos diários no DED+",
            date(2026, 12, 4),
            TipoDeEvento.PRAZO,
            PublicoDoEvento.PROFESSORES,
        ),
        ("Reunião de pais", date(2026, 12, 12), TipoDeEvento.REUNIAO, PublicoDoEvento.ESCOLA),
    ):
        servico_de_calendario.criar_evento(
            sessao, calendario, direcao, titulo=titulo, tipo=tipo, inicio=quando, publico=publico
        )
    sessao.flush()

    # ------------------------------------------------------------- faltas justificadas
    from app.modelos.calendario import MotivoLegal
    from app.servicos import justificadas as servico_de_justificadas

    for inicio, fim, motivo, observacao in (
        (
            date(2026, 10, 5),
            date(2026, 10, 9),
            MotivoLegal.ATESTADO,
            "Atestado de cinco dias entregue na secretaria.",
        ),
        (
            date(2026, 9, 1),
            date(2026, 10, 30),
            MotivoLegal.EXERCICIOS_DOMICILIARES,
            "Cirurgia com recuperação longa; atividades combinadas com os professores.",
        ),
    ):
        candidato = sessao.scalar(
            select(Aluno)
            .join(FrequenciaSnapshot, FrequenciaSnapshot.aluno_id == Aluno.id)
            .where(
                FrequenciaSnapshot.faltas > 20,
                Aluno.id.not_in(
                    select(FaltaJustificada.aluno_id).where(FaltaJustificada.aluno_id.is_not(None))
                ),
            )
            .limit(1)
        )
        if candidato is not None:
            servico_de_justificadas.registrar(
                sessao,
                candidato,
                secretaria,
                inicio=inicio,
                fim=fim,
                motivo=motivo,
                observacao=observacao,
                calendario=calendario,
            )
            sessao.flush()

    # ------------------------------------------------------------- conversas da turma
    primeira_turma = sessao.scalar(
        select(servico_de_conversas.Conversa).where(
            servico_de_conversas.Conversa.turma_id == turmas[0].id
        )
    )
    if primeira_turma is not None:
        sessao.refresh(primeira_turma)
        for autor, texto in (
            (
                usuarios["matematica@exemplo.test"],
                "Pessoal, a prova de recuperação fica na quinta.",
            ),
            (especialista, "Combinado. Vou avisar as famílias dos que estão em busca ativa."),
            (direcao, "Obrigada. Qualquer coisa me chamem."),
        ):
            servico_de_mensagens.enviar(sessao, primeira_turma, autor, conteudo={"texto": texto})
    sessao.commit()

    total_de_alunos = sessao.scalar(select(Aluno).where(Aluno.escola_id == escola.id))
    quantos = len(list(sessao.scalars(select(Aluno))))
    abertos = len(list(sessao.scalars(select(Alerta).where(Alerta.resolvido_em.is_(None)))))
    sessao.close()

    print("Dados fictícios criados.", file=sys.stderr)
    print(f"  Escola: {escola.nome}", file=sys.stderr)
    print(f"  Turmas: {len(turmas)} · Alunos: {quantos}", file=sys.stderr)
    print(f"  Equipe: {len(EQUIPE)} usuários · Alertas abertos: {abertos}", file=sys.stderr)
    print("", file=sys.stderr)
    print("  Para entrar, em http://localhost:4200 :", file=sys.stderr)
    print(f"    e-mail: {EQUIPE[0][0]}  (direção)", file=sys.stderr)
    print(f"    senha:  {SENHA_DEMONSTRACAO}", file=sys.stderr)
    print("", file=sys.stderr)
    print("  A mesma senha vale para as outras contas fictícias:", file=sys.stderr)
    for email, nome, perfil, _ in EQUIPE[1:]:
        print(f"    {email:<28} {nome} · {perfil}", file=sys.stderr)
    assert total_de_alunos is not None


if __name__ == "__main__":
    semear()
