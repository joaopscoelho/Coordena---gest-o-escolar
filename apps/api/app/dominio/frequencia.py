"""Regras de negocio de frequencia (escopo, secao 6).

Sao funcoes puras, sem banco e sem FastAPI, justamente para que a parte juridica
do sistema possa ser conferida com testes e lida por quem nao programa.
Cada funcao cita a regra (RN) e a base legal correspondente.
"""

from dataclasses import dataclass
from enum import StrEnum

# --------------------------------------------------------------------- limites
#: RN01 - frequencia minima para nao reprovar por falta (LDB, art. 24, VI).
FREQUENCIA_MINIMA = 0.75
#: RN02 - o limite de faltas e 25% dos dias letivos; avisamos o Conselho Tutelar
#: quando as faltas passam de 30% desse limite, ou seja, 7,5% dos dias letivos
#: (LDB, art. 12, VIII).
FRACAO_FALTAS_CONSELHO_TUTELAR = 0.075
#: RN03 - dias letivos seguidos sem vir que abrem busca ativa (ajustavel por escola).
DIAS_SEGUIDOS_BUSCA_ATIVA_PADRAO = 5
#: RN04 - frequencia minima mensal do Pe-de-Meia.
FREQUENCIA_MINIMA_PE_DE_MEIA = 0.80
#: RN05 - media parcial minima antes de alertar (ajustavel por escola).
MEDIA_MINIMA_PADRAO = 60.0
#: RN08 - minimo de dias letivos no ano (LDB, art. 24, I).
DIAS_LETIVOS_MINIMOS_ANO = 200


class TipoAusenciaLegal(StrEnum):
    """RN07 - ausencias que saem da conta de frequencia, com a base legal.

    Atencao: atestado medico comum NAO esta aqui. Pela RN06 o atestado justifica
    a falta, mas a falta continua contando para a frequencia.
    """

    EXERCICIOS_DOMICILIARES = "exercicios_domiciliares"
    GESTANTE = "gestante"
    GUARDA_RELIGIOSA = "guarda_religiosa"
    SERVICO_MILITAR = "servico_militar"


BASE_LEGAL: dict[TipoAusenciaLegal, str] = {
    TipoAusenciaLegal.EXERCICIOS_DOMICILIARES: "Decreto-Lei 1.044/1969",
    TipoAusenciaLegal.GESTANTE: "Lei 6.202/1975",
    TipoAusenciaLegal.GUARDA_RELIGIOSA: "LDB, art. 7-A (Lei 13.796/2019)",
    TipoAusenciaLegal.SERVICO_MILITAR: "Decreto-Lei 715/1969",
}


class SituacaoPeDeMeia(StrEnum):
    REGULAR = "regular"
    PARCELA_LIBERADA_PELA_MEDIA = "parcela_liberada_pela_media"
    PARCELA_BLOQUEADA = "parcela_bloqueada"


# ------------------------------------------------------------------ calculos
def percentual_presenca(dias_letivos: int, faltas: int) -> float:
    """Fracao de presenca entre 0 e 1. Sem dias letivos, devolve 0."""
    if dias_letivos <= 0:
        return 0.0
    presencas = max(dias_letivos - faltas, 0)
    return presencas / dias_letivos


def risco_reprovacao_por_falta(percentual: float) -> bool:
    """RN01 - abaixo de 75% no ano: risco de reprovacao por falta."""
    return percentual < FREQUENCIA_MINIMA


def limite_faltas_conselho_tutelar(dias_letivos: int) -> float:
    """RN02 - numero de faltas a partir do qual se avisa o Conselho Tutelar."""
    return dias_letivos * FRACAO_FALTAS_CONSELHO_TUTELAR


def alerta_conselho_tutelar(dias_letivos: int, faltas: int) -> bool:
    """RN02 - compara as faltas totais, justificadas inclusive (RN06)."""
    if dias_letivos <= 0:
        return False
    return faltas > limite_faltas_conselho_tutelar(dias_letivos)


def abre_busca_ativa(faltas_seguidas: int, limite: int = DIAS_SEGUIDOS_BUSCA_ATIVA_PADRAO) -> bool:
    """RN03 - dias letivos seguidos sem vir e sem justificativa."""
    return faltas_seguidas >= limite


def situacao_pe_de_meia(
    percentual_no_mes: float, percentual_no_ano: float | None = None
) -> SituacaoPeDeMeia:
    """RN04 - menos de 80% no mes bloqueia a parcela.

    A parcela volta a ser liberada se a media do ano alcancar 80%.
    """
    if percentual_no_mes >= FREQUENCIA_MINIMA_PE_DE_MEIA:
        return SituacaoPeDeMeia.REGULAR
    if percentual_no_ano is not None and percentual_no_ano >= FREQUENCIA_MINIMA_PE_DE_MEIA:
        return SituacaoPeDeMeia.PARCELA_LIBERADA_PELA_MEDIA
    return SituacaoPeDeMeia.PARCELA_BLOQUEADA


def alerta_de_media(media: float | None, limite: float = MEDIA_MINIMA_PADRAO) -> bool:
    """RN05 - media parcial abaixo do limite da escola."""
    return media is not None and media < limite


def ano_letivo_valido(dias_letivos: int) -> bool:
    """RN08 - o ano precisa ter no minimo 200 dias letivos."""
    return dias_letivos >= DIAS_LETIVOS_MINIMOS_ANO


def estimar_dias_letivos(faltas: int, percentual_presenca_informado: float) -> int | None:
    """RF32 - quando a planilha nao traz dias letivos.

    Usa faltas / (1 - % de presenca). Com presenca de 100% a conta nao fecha,
    porque nao havendo faltas nao ha como inferir o periodo: devolve None.
    """
    if not 0.0 <= percentual_presenca_informado < 1.0:
        return None
    if faltas <= 0:
        return None
    return round(faltas / (1.0 - percentual_presenca_informado))


# ------------------------------------------------------------------ resumo
@dataclass(frozen=True, slots=True)
class SituacaoDoAluno:
    """Retrato da frequencia de um aluno, do jeito que a tela mostra (RF12 a RF15)."""

    percentual_presenca: float
    risco_reprovacao: bool
    alerta_conselho_tutelar: bool
    faltas_justificadas: int
    busca_ativa: bool
    pe_de_meia: SituacaoPeDeMeia | None
    alerta_media: bool

    @property
    def tem_alerta(self) -> bool:
        return (
            self.risco_reprovacao
            or self.alerta_conselho_tutelar
            or self.busca_ativa
            or self.alerta_media
            or self.pe_de_meia == SituacaoPeDeMeia.PARCELA_BLOQUEADA
        )


def avaliar_aluno(
    *,
    dias_letivos: int,
    faltas: int,
    faltas_seguidas: int = 0,
    faltas_justificadas: int = 0,
    dias_letivos_no_mes: int | None = None,
    faltas_no_mes: int | None = None,
    media_parcial: float | None = None,
    participa_pe_de_meia: bool = False,
    limite_busca_ativa: int = DIAS_SEGUIDOS_BUSCA_ATIVA_PADRAO,
    limite_media: float = MEDIA_MINIMA_PADRAO,
) -> SituacaoDoAluno:
    """Aplica de uma vez as regras RN01 a RN06 sobre os numeros de um aluno."""
    percentual = percentual_presenca(dias_letivos, faltas)

    pe_de_meia: SituacaoPeDeMeia | None = None
    if participa_pe_de_meia and dias_letivos_no_mes and faltas_no_mes is not None:
        pe_de_meia = situacao_pe_de_meia(
            percentual_presenca(dias_letivos_no_mes, faltas_no_mes), percentual
        )

    return SituacaoDoAluno(
        percentual_presenca=percentual,
        risco_reprovacao=risco_reprovacao_por_falta(percentual),
        alerta_conselho_tutelar=alerta_conselho_tutelar(dias_letivos, faltas),
        faltas_justificadas=faltas_justificadas,
        busca_ativa=abre_busca_ativa(faltas_seguidas, limite_busca_ativa),
        pe_de_meia=pe_de_meia,
        alerta_media=alerta_de_media(media_parcial, limite_media),
    )
