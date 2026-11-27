"""Calendário letivo da escola (RF23 a RF26)."""

from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tempo import agora_utc, hoje_na_escola
from app.dominio import calendario as regras
from app.modelos.aviso import TipoAviso
from app.modelos.calendario import (
    Calendario,
    DiaDoCalendario,
    Evento,
    Periodo,
    PublicoDoEvento,
    TipoDeDia,
)
from app.modelos.escola import Escola
from app.modelos.turma import UsuarioTurma
from app.modelos.usuario import Usuario
from app.servicos import avisos as servico_de_avisos

#: Quantos dias antes o sistema avisa de um evento (RF26).
ANTECEDENCIA_DO_AVISO = 3


class CalendarioInvalido(Exception):
    pass


def faixas(calendario: Calendario) -> list[regras.FaixaDeDias]:
    return [
        regras.FaixaDeDias(dia.inicio, dia.fim, letivo=dia.conta_como_letivo)
        for dia in calendario.dias
    ]


def obter(sessao: Session, escola_id: int, ano: int) -> Calendario | None:
    return sessao.scalar(
        select(Calendario).where(Calendario.escola_id == escola_id, Calendario.ano == ano)
    )


def criar(
    sessao: Session,
    escola: Escola,
    *,
    ano: int,
    inicio: date,
    fim: date,
    periodos: list[dict[str, Any]] | None = None,
) -> Calendario:
    if fim <= inicio:
        raise CalendarioInvalido("O fim do ano letivo tem de ser depois do início.")
    if obter(sessao, escola.id, ano) is not None:
        raise CalendarioInvalido(f"O calendário de {ano} já está cadastrado.")

    calendario = Calendario(escola_id=escola.id, ano=ano, inicio=inicio, fim=fim)
    sessao.add(calendario)
    sessao.flush()

    for periodo in periodos or []:
        sessao.add(
            Periodo(
                calendario_id=calendario.id,
                nome=str(periodo["nome"]),
                inicio=periodo["inicio"],
                fim=periodo["fim"],
            )
        )
    sessao.flush()
    return calendario


def marcar_dia(
    sessao: Session,
    calendario: Calendario,
    *,
    inicio: date,
    fim: date,
    nome: str,
    tipo: TipoDeDia,
) -> DiaDoCalendario:
    if fim < inicio:
        raise CalendarioInvalido("O fim do período tem de ser depois do início.")
    if tipo == TipoDeDia.SABADO_LETIVO and inicio.weekday() != regras.SABADO:
        raise CalendarioInvalido("Sábado letivo precisa cair num sábado.")

    dia = DiaDoCalendario(
        calendario_id=calendario.id, inicio=inicio, fim=fim, nome=nome.strip(), tipo=tipo
    )
    sessao.add(dia)
    sessao.flush()
    sessao.refresh(calendario)
    return dia


def contar_dias_letivos(calendario: Calendario, inicio: date, fim: date) -> int:
    """Dias letivos entre duas datas, respeitando o calendário da escola."""
    limite_inicio = max(inicio, calendario.inicio)
    limite_fim = min(fim, calendario.fim)
    return regras.contar_dias_letivos(limite_inicio, limite_fim, faixas(calendario))


def resumo(sessao: Session, calendario: Calendario, hoje: date | None = None) -> dict[str, Any]:
    """RF25 - total, até hoje, restantes, por período, e o alerta dos 200 dias."""
    hoje = hoje or hoje_na_escola()
    marcadas = faixas(calendario)
    contagem = regras.contagem_do_ano(calendario.inicio, calendario.fim, hoje, marcadas)

    return {
        "ano": calendario.ano,
        "inicio": calendario.inicio,
        "fim": calendario.fim,
        "dias_letivos": contagem.total,
        "ate_hoje": contagem.ate_hoje,
        "restantes": contagem.restantes,
        "fecha_o_minimo": contagem.fecha_o_minimo,
        "faltam_para_o_minimo": contagem.faltam,
        "periodos": [
            {
                "id": periodo.id,
                "nome": periodo.nome,
                "inicio": periodo.inicio,
                "fim": periodo.fim,
                "dias_letivos": regras.contar_dias_letivos(periodo.inicio, periodo.fim, marcadas),
            }
            for periodo in sorted(calendario.periodos, key=lambda item: item.inicio)
        ],
        "dias": [
            {
                "id": dia.id,
                "inicio": dia.inicio,
                "fim": dia.fim,
                "nome": dia.nome,
                "tipo": str(dia.tipo),
                "conta_como_letivo": dia.conta_como_letivo,
            }
            for dia in sorted(calendario.dias, key=lambda item: item.inicio)
        ],
    }


# ------------------------------------------------------------------ eventos
def _quem_ve(sessao: Session, calendario: Calendario, evento: Evento) -> list[int]:
    from app.core.perfis import Perfil

    consulta = select(Usuario.id).where(
        Usuario.escola_id == calendario.escola_id,
        Usuario.ativo.is_(True),
        Usuario.perfil != Perfil.PENDENTE,
    )
    if evento.publico == PublicoDoEvento.DIRECAO:
        consulta = consulta.where(Usuario.perfil == Perfil.DIRECAO)
    elif evento.publico == PublicoDoEvento.PROFESSORES:
        consulta = consulta.where(Usuario.id.in_(select(UsuarioTurma.usuario_id).distinct()))
    return list(sessao.scalars(consulta))


def criar_evento(
    sessao: Session,
    calendario: Calendario,
    autor: Usuario,
    *,
    titulo: str,
    tipo,
    inicio: date,
    fim: date | None = None,
    hora=None,
    descricao: str | None = None,
    publico: PublicoDoEvento = PublicoDoEvento.EQUIPE,
    avisar_no_canal: bool = False,
) -> Evento:
    """RF24 - evento com público e opção de avisar no canal de comunicados."""
    if not titulo.strip():
        raise CalendarioInvalido("O evento precisa de um título.")
    fim = fim or inicio
    if fim < inicio:
        raise CalendarioInvalido("O fim do evento tem de ser depois do início.")

    evento = Evento(
        calendario_id=calendario.id,
        titulo=titulo.strip(),
        tipo=tipo,
        inicio=inicio,
        fim=fim,
        hora=hora,
        descricao=descricao,
        publico=publico,
        criado_por_id=autor.id,
    )
    sessao.add(evento)
    sessao.flush()

    if avisar_no_canal:
        from app.servicos import comunicados as servico_de_comunicados

        quando = f"{inicio:%d/%m}" + (f" às {hora:%H:%M}" if hora else "")
        servico_de_comunicados.publicar(
            sessao,
            autor,
            titulo=evento.titulo,
            texto=f"{quando}. {descricao or ''}".strip(),
            prazo=inicio,
            pede_confirmacao=False,
        )
    return evento


def eventos_do_periodo(
    sessao: Session, calendario: Calendario, inicio: date, fim: date
) -> list[Evento]:
    return list(
        sessao.scalars(
            select(Evento)
            .where(
                Evento.calendario_id == calendario.id,
                Evento.fim >= inicio,
                Evento.inicio <= fim,
            )
            .order_by(Evento.inicio, Evento.hora)
        )
    )


def avisar_eventos_proximos(
    sessao: Session, calendario: Calendario, hoje: date | None = None
) -> int:
    """RF26 - avisa uma vez cada evento que começa nos próximos dias."""
    hoje = hoje or hoje_na_escola()
    limite = hoje + timedelta(days=ANTECEDENCIA_DO_AVISO)

    proximos = sessao.scalars(
        select(Evento).where(
            Evento.calendario_id == calendario.id,
            Evento.inicio >= hoje,
            Evento.inicio <= limite,
            Evento.avisado_em.is_(None),
        )
    )

    avisados = 0
    for evento in proximos:
        pessoas = _quem_ve(sessao, calendario, evento)
        if pessoas:
            quando = "hoje" if evento.inicio == hoje else f"em {evento.inicio:%d/%m}"
            servico_de_avisos.criar(
                sessao,
                pessoas,
                tipo=TipoAviso.EVENTO,
                titulo=evento.titulo,
                texto=f"Acontece {quando}.",
                link={"evento_id": evento.id, "calendario": True},
            )
        evento.avisado_em = agora_utc()
        sessao.add(evento)
        avisados += 1
    return avisados
