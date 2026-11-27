"""Abertura e fechamento dos alertas de frequência (RF12 a RF17).

Os limites vêm de `app/dominio/frequencia.py`, que traduz a legislação. Aqui
cuida-se só de abrir o alerta quando a situação aparece e fechá-lo quando ela
deixa de existir — o histórico fica, para a escola poder mostrar o que fez.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tempo import agora_utc
from app.dominio import frequencia as regras
from app.modelos.aluno import Aluno
from app.modelos.escola import Escola
from app.modelos.frequencia import Alerta, Severidade, TipoAlerta

#: Texto que o app mostra ao lado de cada alerta, explicando de onde ele vem.
EXPLICACAO: dict[TipoAlerta, str] = {
    TipoAlerta.REPROVACAO_POR_FALTA: (
        "Frequência abaixo de 75% no ano: risco de reprovação por falta (LDB, art. 24, VI)."
    ),
    TipoAlerta.CONSELHO_TUTELAR: (
        "Faltas acima de 7,5% dos dias letivos: caso de comunicação ao Conselho Tutelar "
        "(LDB, art. 12, VIII)."
    ),
    TipoAlerta.BUSCA_ATIVA: (
        "Dias letivos seguidos sem vir e sem justificativa: abrir busca ativa."
    ),
    TipoAlerta.PE_DE_MEIA: (
        "Frequência do mês abaixo de 80%: a parcela do Pé-de-Meia fica bloqueada."
    ),
    TipoAlerta.MEDIA: "Média parcial abaixo do limite definido pela escola.",
}


@dataclass(slots=True)
class MudancaDeAlertas:
    abertos: list[tuple[int, TipoAlerta]]
    fechados: list[tuple[int, TipoAlerta]]

    @property
    def resumo(self) -> dict[str, int]:
        return {"abertos": len(self.abertos), "fechados": len(self.fechados)}


def limites_da_escola(escola: Escola) -> tuple[int, float]:
    """RN10 - cada escola ajusta o gatilho da busca ativa e o limite de média."""
    dias = int(escola.configuracao("dias_busca_ativa", regras.DIAS_SEGUIDOS_BUSCA_ATIVA_PADRAO))
    media = float(escola.configuracao("media_minima", regras.MEDIA_MINIMA_PADRAO))
    return dias, media


def avaliar(
    escola: Escola,
    *,
    dias_letivos: int | None,
    faltas: int | None,
    faltas_seguidas: int | None,
    faltas_justificadas: int | None,
    dias_mes: int | None,
    faltas_mes: int | None,
    media: float | None,
    participa_pe_de_meia: bool,
) -> dict[TipoAlerta, Severidade]:
    """Quais alertas a situação do aluno pede, agora."""
    limite_busca, limite_media = limites_da_escola(escola)
    situacao = regras.avaliar_aluno(
        dias_letivos=dias_letivos or 0,
        faltas=faltas or 0,
        faltas_seguidas=faltas_seguidas or 0,
        faltas_justificadas=faltas_justificadas or 0,
        dias_letivos_no_mes=dias_mes,
        faltas_no_mes=faltas_mes,
        media_parcial=media,
        participa_pe_de_meia=participa_pe_de_meia,
        limite_busca_ativa=limite_busca,
        limite_media=limite_media,
    )

    pedidos: dict[TipoAlerta, Severidade] = {}
    if situacao.risco_reprovacao:
        pedidos[TipoAlerta.REPROVACAO_POR_FALTA] = Severidade.GRAVE
    if situacao.alerta_conselho_tutelar:
        pedidos[TipoAlerta.CONSELHO_TUTELAR] = Severidade.GRAVE
    if situacao.busca_ativa:
        pedidos[TipoAlerta.BUSCA_ATIVA] = Severidade.GRAVE
    if situacao.pe_de_meia == regras.SituacaoPeDeMeia.PARCELA_BLOQUEADA:
        pedidos[TipoAlerta.PE_DE_MEIA] = Severidade.ATENCAO
    if situacao.alerta_media:
        pedidos[TipoAlerta.MEDIA] = Severidade.ATENCAO
    return pedidos


def aplicar(
    sessao: Session,
    aluno: Aluno,
    pedidos: dict[TipoAlerta, Severidade],
    *,
    importacao_id: int | None = None,
    detalhes: dict[TipoAlerta, str] | None = None,
) -> MudancaDeAlertas:
    """Abre o que falta, fecha o que deixou de valer e devolve o que mudou."""
    agora = agora_utc()
    abertos_hoje = {
        alerta.tipo: alerta
        for alerta in sessao.scalars(
            select(Alerta).where(Alerta.aluno_id == aluno.id, Alerta.resolvido_em.is_(None))
        )
    }

    mudanca = MudancaDeAlertas(abertos=[], fechados=[])

    for tipo, severidade in pedidos.items():
        existente = abertos_hoje.get(tipo)
        if existente is None:
            sessao.add(
                Alerta(
                    aluno_id=aluno.id,
                    tipo=tipo,
                    severidade=severidade,
                    detalhe=(detalhes or {}).get(tipo),
                    aberto_em=agora,
                    importacao_id=importacao_id,
                )
            )
            mudanca.abertos.append((aluno.id, tipo))
        else:
            existente.severidade = severidade
            if detalhes and tipo in detalhes:
                existente.detalhe = detalhes[tipo]
            sessao.add(existente)

    for tipo, alerta in abertos_hoje.items():
        if tipo not in pedidos:
            alerta.resolvido_em = agora
            sessao.add(alerta)
            mudanca.fechados.append((aluno.id, tipo))

    return mudanca


def abertos_do_aluno(sessao: Session, aluno_id: int) -> list[Alerta]:
    return list(
        sessao.scalars(
            select(Alerta)
            .where(Alerta.aluno_id == aluno_id, Alerta.resolvido_em.is_(None))
            .order_by(Alerta.severidade.desc(), Alerta.aberto_em)
        )
    )
