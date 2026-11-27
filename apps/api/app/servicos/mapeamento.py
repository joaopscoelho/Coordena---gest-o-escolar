"""Reconhecimento das colunas da planilha (RF29).

Cada campo que o sistema entende tem uma lista de nomes já vistos nas planilhas
da rede. A comparação ignora acento, maiúscula e pontuação, e quem importa pode
corrigir o que o sistema errou — a correção fica guardada pela assinatura do
cabeçalho e vale para as próximas importações.
"""

from dataclasses import dataclass

from app.modelos.frequencia import TipoImportacao
from app.servicos.planilha import Aba, normalizar


@dataclass(frozen=True, slots=True)
class Campo:
    chave: str
    rotulo: str
    nomes: tuple[str, ...]
    obrigatorio_no_completo: bool = False
    obrigatorio_na_busca_ativa: bool = False


CAMPOS: tuple[Campo, ...] = (
    Campo(
        "matricula",
        "Matrícula ou ID do aluno",
        ("matricula", "id aluno", "id do aluno", "codigo do aluno", "ra", "inep", "id"),
        obrigatorio_no_completo=True,
        obrigatorio_na_busca_ativa=True,
    ),
    Campo(
        "nome",
        "Nome do aluno",
        ("nome", "estudante", "aluno", "nome do aluno", "nome do estudante"),
        obrigatorio_no_completo=True,
        obrigatorio_na_busca_ativa=True,
    ),
    Campo(
        "turma",
        "Turma",
        ("turma", "codigo da turma", "turma codigo", "classe"),
        obrigatorio_na_busca_ativa=True,
    ),
    Campo(
        "dias_letivos",
        "Dias letivos",
        ("dias letivos", "dias letivos no ano", "total de dias", "dias", "carga"),
    ),
    Campo(
        "faltas",
        "Faltas no ano",
        ("faltas", "faltas totais", "faltas no ano", "total de faltas", "n faltas", "ausencias"),
        obrigatorio_no_completo=True,
        obrigatorio_na_busca_ativa=True,
    ),
    Campo(
        "faltas_justificadas",
        "Faltas justificadas",
        ("faltas justificadas", "justificadas", "faltas abonadas", "abonos"),
    ),
    Campo(
        "dias_mes",
        "Dias letivos do mês",
        ("dias letivos do mes", "dias do mes", "dias no mes", "dias mes"),
    ),
    Campo(
        "faltas_mes",
        "Faltas do mês",
        ("faltas do mes", "faltas no mes", "faltas mes", "faltas mensais"),
    ),
    Campo(
        "faltas_seguidas",
        "Faltas seguidas",
        ("faltas seguidas", "faltas consecutivas", "consecutivas", "ausencias seguidas"),
    ),
    Campo(
        "percentual_presenca",
        "Percentual de presença",
        ("presenca", "percentual de presenca", "presenca", "frequencia", "percentual", "pres"),
    ),
    Campo("media", "Média parcial", ("media", "media parcial", "media geral", "nota")),
    Campo(
        "pe_de_meia",
        "Pé-de-Meia",
        ("pe de meia", "pe de meia", "pdm", "programa", "bolsa"),
    ),
)

POR_CHAVE = {campo.chave: campo for campo in CAMPOS}


def obrigatorios(tipo: TipoImportacao) -> list[Campo]:
    if tipo == TipoImportacao.BUSCA_ATIVA:
        return [campo for campo in CAMPOS if campo.obrigatorio_na_busca_ativa]
    return [campo for campo in CAMPOS if campo.obrigatorio_no_completo]


def _pontuacao(nome_da_coluna: str, campo: Campo) -> int:
    """Quanto maior, melhor o encaixe. Zero quer dizer que não serve."""
    normalizado = normalizar(nome_da_coluna)
    if not normalizado:
        return 0
    for nome in campo.nomes:
        if normalizado == nome:
            return 100
    for nome in campo.nomes:
        if normalizado.startswith(nome) or nome.startswith(normalizado):
            return 70
    for nome in campo.nomes:
        if nome in normalizado:
            return 50 + len(nome)
    return 0


def adivinhar(aba: Aba) -> dict[str, str]:
    """Liga cada campo do sistema à coluna da planilha que melhor combina."""
    candidatos: list[tuple[int, str, str]] = []
    for coluna in aba.cabecalho:
        for campo in CAMPOS:
            pontos = _pontuacao(coluna, campo)
            if pontos:
                candidatos.append((pontos, campo.chave, coluna))

    candidatos.sort(key=lambda item: (-item[0], item[1]))
    mapa: dict[str, str] = {}
    colunas_usadas: set[str] = set()
    for _, chave, coluna in candidatos:
        if chave in mapa or coluna in colunas_usadas:
            continue
        mapa[chave] = coluna
        colunas_usadas.add(coluna)
    return mapa


def faltando(mapa: dict[str, str], tipo: TipoImportacao) -> list[Campo]:
    return [campo for campo in obrigatorios(tipo) if not mapa.get(campo.chave)]


def descrever_campos() -> list[dict[str, object]]:
    """Para o app montar a tela de ajuste do mapeamento."""
    return [
        {
            "chave": campo.chave,
            "rotulo": campo.rotulo,
            "obrigatorio_no_completo": campo.obrigatorio_no_completo,
            "obrigatorio_na_busca_ativa": campo.obrigatorio_na_busca_ativa,
        }
        for campo in CAMPOS
    ]
