"""Leitura do codigo de turma usado pela SEE-MG.

Exemplos vistos nas planilhas da escola (escopo, secao 7.1):

    1 EM REG 5 - 2079510
    9 EF AF REG 1 - 2084339

O ultimo numero e o codigo da turma e e a chave das importacoes.
"""

import re
from dataclasses import dataclass

#: Etapas conhecidas, das mais especificas para as mais gerais.
ETAPAS = ("EF AI", "EF AF", "EJA EF", "EJA EM", "EF", "EM", "EJA")

_PADRAO = re.compile(
    r"""^\s*
    (?P<serie>\d{1,2})\s*(?:º|o|º)?\s*          # 1, 1º, 9o
    (?P<etapa>EF\s+AI|EF\s+AF|EJA\s+EF|EJA\s+EM|EF|EM|EJA)\s+
    (?P<modalidade>[A-Z]{2,10})\s+                   # REG, INT, ...
    (?P<numero>\d{1,3})\s*
    -\s*(?P<codigo>\d{4,12})\s*$""",
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True, slots=True)
class TurmaLida:
    codigo_externo: str
    serie: str
    etapa: str
    modalidade: str
    numero: int
    nome_exibicao: str
    original: str


class CodigoDeTurmaInvalido(ValueError):
    pass


def ler_codigo_de_turma(texto: str) -> TurmaLida:
    """Separa o texto da turma em partes. Levanta CodigoDeTurmaInvalido se nao reconhecer."""
    if not texto or not texto.strip():
        raise CodigoDeTurmaInvalido("A turma veio vazia.")

    encontrado = _PADRAO.match(texto)
    if not encontrado:
        raise CodigoDeTurmaInvalido(
            f"Nao reconheci a turma {texto.strip()!r}. "
            "O formato esperado e algo como '1º EM REG 5 - 2079510'."
        )

    partes = encontrado.groupdict()
    etapa = re.sub(r"\s+", " ", partes["etapa"].upper())
    serie = f"{int(partes['serie'])}º"
    numero = int(partes["numero"])

    return TurmaLida(
        codigo_externo=partes["codigo"],
        serie=serie,
        etapa=etapa,
        modalidade=partes["modalidade"].upper(),
        numero=numero,
        nome_exibicao=f"{serie} {etapa} {numero}",
        original=texto.strip(),
    )


def tentar_ler_codigo_de_turma(texto: str) -> TurmaLida | None:
    try:
        return ler_codigo_de_turma(texto)
    except CodigoDeTurmaInvalido:
        return None
