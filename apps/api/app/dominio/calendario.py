"""Contagem de dias letivos (RN08, RF25).

Função pura: recebe a estrutura do calendário e devolve números. Sem banco e sem
framework, porque é a conta que decide se o ano fecha os 200 dias exigidos pela
LDB e quantos dias uma falta justificada cobre.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

#: Segunda a sexta. Sábado letivo entra à parte, quando a escola marca.
DIAS_DE_AULA = (0, 1, 2, 3, 4)
SABADO = 5
MINIMO_POR_ANO = 200


@dataclass(frozen=True, slots=True)
class FaixaDeDias:
    """Um intervalo marcado no calendário: feriado, recesso ou sábado letivo."""

    inicio: date
    fim: date
    letivo: bool = False

    def contem(self, dia: date) -> bool:
        return self.inicio <= dia <= self.fim


def _cada_dia(inicio: date, fim: date) -> Iterable[date]:
    dia = inicio
    while dia <= fim:
        yield dia
        dia += timedelta(days=1)


def e_dia_letivo(dia: date, faixas: Iterable[FaixaDeDias]) -> bool:
    """Um dia conta quando é dia de semana e não foi excluído, ou é sábado letivo."""
    faixas = list(faixas)
    sabado_letivo = any(faixa.letivo and faixa.contem(dia) for faixa in faixas)
    if sabado_letivo:
        return True
    if dia.weekday() not in DIAS_DE_AULA:
        return False
    return not any(not faixa.letivo and faixa.contem(dia) for faixa in faixas)


def contar_dias_letivos(inicio: date, fim: date, faixas: Iterable[FaixaDeDias] = ()) -> int:
    """Dias letivos entre duas datas, inclusive."""
    if fim < inicio:
        return 0
    faixas = list(faixas)
    return sum(1 for dia in _cada_dia(inicio, fim) if e_dia_letivo(dia, faixas))


def dias_letivos_do_ano(inicio: date, fim: date, faixas: Iterable[FaixaDeDias] = ()) -> int:
    return contar_dias_letivos(inicio, fim, faixas)


def ano_fecha_o_minimo(total: int) -> bool:
    """RN08 - o ano letivo precisa de 200 dias."""
    return total >= MINIMO_POR_ANO


def faltam_para_o_minimo(total: int) -> int:
    return max(MINIMO_POR_ANO - total, 0)


@dataclass(frozen=True, slots=True)
class ContagemDoAno:
    total: int
    ate_hoje: int
    restantes: int
    fecha_o_minimo: bool
    faltam: int


def contagem_do_ano(
    inicio: date, fim: date, hoje: date, faixas: Iterable[FaixaDeDias] = ()
) -> ContagemDoAno:
    """RF25 - total do ano, quanto já passou e quanto falta."""
    faixas = list(faixas)
    total = contar_dias_letivos(inicio, fim, faixas)
    if hoje < inicio:
        ate_hoje = 0
    elif hoje >= fim:
        ate_hoje = total
    else:
        ate_hoje = contar_dias_letivos(inicio, hoje, faixas)
    return ContagemDoAno(
        total=total,
        ate_hoje=ate_hoje,
        restantes=max(total - ate_hoje, 0),
        fecha_o_minimo=ano_fecha_o_minimo(total),
        faltam=faltam_para_o_minimo(total),
    )


def periodos_se_sobrepoem(inicio_a: date, fim_a: date, inicio_b: date, fim_b: date) -> bool:
    """RF22 - dois períodos de falta justificada não podem se cruzar."""
    return inicio_a <= fim_b and inicio_b <= fim_a
