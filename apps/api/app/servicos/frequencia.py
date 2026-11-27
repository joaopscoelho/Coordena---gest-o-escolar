"""Consultas do painel de frequência (RF12 a RF15, RF17).

Os números vêm sempre do retrato mais recente de cada aluno — o que foi gravado
na última importação aplicada que o incluiu.
"""

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.perfis import ve_todas_as_turmas
from app.dominio import frequencia as regras
from app.modelos.aluno import Aluno
from app.modelos.frequencia import (
    Alerta,
    BuscaAtiva,
    FrequenciaSnapshot,
    Importacao,
    RegistroAluno,
    SituacaoBuscaAtiva,
    SituacaoImportacao,
    TipoAlerta,
)
from app.modelos.usuario import Usuario
from app.servicos import alertas as servico_de_alertas

FAIXAS = ("abaixo_de_50", "entre_50_e_75", "entre_75_e_90", "acima_de_90")
ROTULO_DA_FAIXA = {
    "abaixo_de_50": "Abaixo de 50%",
    "entre_50_e_75": "De 50% a 75%",
    "entre_75_e_90": "De 75% a 90%",
    "acima_de_90": "Acima de 90%",
    "sem_dados": "Sem dados",
}


@dataclass(slots=True)
class AlunoNaLista:
    aluno: Aluno
    retrato: FrequenciaSnapshot | None
    alertas: list[Alerta] = field(default_factory=list)
    busca_ativa: BuscaAtiva | None = None

    @property
    def percentual(self) -> float | None:
        return self.retrato.percentual_presenca if self.retrato else None


def faixa_de(percentual: float | None) -> str:
    if percentual is None:
        return "sem_dados"
    if percentual < 0.50:
        return "abaixo_de_50"
    if percentual < 0.75:
        return "entre_50_e_75"
    if percentual < 0.90:
        return "entre_75_e_90"
    return "acima_de_90"


def turmas_permitidas(sessao: Session, usuario: Usuario) -> list[int] | None:
    """RF18 - None quer dizer "todas"."""
    if ve_todas_as_turmas(usuario.perfil):
        return None
    return usuario.ids_das_turmas


def _ultimo_retrato_por_aluno(sessao: Session, escola_id: int) -> dict[int, FrequenciaSnapshot]:
    """O retrato mais recente de cada aluno, entre as importações aplicadas."""
    aplicadas = select(Importacao.id).where(
        Importacao.escola_id == escola_id,
        Importacao.situacao == SituacaoImportacao.APLICADA,
    )
    mais_recentes = (
        select(
            FrequenciaSnapshot.aluno_id,
            func.max(FrequenciaSnapshot.id).label("retrato_id"),
        )
        .where(FrequenciaSnapshot.importacao_id.in_(aplicadas))
        .group_by(FrequenciaSnapshot.aluno_id)
        .subquery()
    )
    consulta = select(FrequenciaSnapshot).join(
        mais_recentes, FrequenciaSnapshot.id == mais_recentes.c.retrato_id
    )
    return {retrato.aluno_id: retrato for retrato in sessao.scalars(consulta)}


def listar_alunos(
    sessao: Session,
    usuario: Usuario,
    *,
    turma_id: int | None = None,
    alerta: TipoAlerta | None = None,
    q: str | None = None,
    somente_com_alerta: bool = False,
    limite: int = 400,
) -> list[AlunoNaLista]:
    """RF14 - lista com filtros por turma, tipo de alerta e busca por nome ou matrícula."""
    consulta = (
        select(Aluno)
        .where(Aluno.escola_id == usuario.escola_id, Aluno.ativo.is_(True))
        .order_by(Aluno.nome)
    )
    permitidas = turmas_permitidas(sessao, usuario)
    if permitidas is not None:
        if not permitidas:
            return []
        consulta = consulta.where(Aluno.turma_id.in_(permitidas))
    if turma_id is not None:
        consulta = consulta.where(Aluno.turma_id == turma_id)
    if q:
        termo = f"%{q.strip()}%"
        consulta = consulta.where(or_(Aluno.nome.like(termo), Aluno.matricula.like(termo)))

    alunos = list(sessao.scalars(consulta.limit(min(limite, 1000))))
    if not alunos:
        return []

    ids = [aluno.id for aluno in alunos]
    retratos = _ultimo_retrato_por_aluno(sessao, usuario.escola_id)

    abertos: dict[int, list[Alerta]] = {}
    for linha in sessao.scalars(
        select(Alerta).where(Alerta.aluno_id.in_(ids), Alerta.resolvido_em.is_(None))
    ):
        abertos.setdefault(linha.aluno_id, []).append(linha)

    buscas: dict[int, BuscaAtiva] = {}
    for busca in sessao.scalars(
        select(BuscaAtiva).where(
            BuscaAtiva.aluno_id.in_(ids),
            BuscaAtiva.situacao != SituacaoBuscaAtiva.ENCERRADA,
        )
    ):
        buscas[busca.aluno_id] = busca

    itens = [
        AlunoNaLista(
            aluno=aluno,
            retrato=retratos.get(aluno.id),
            alertas=abertos.get(aluno.id, []),
            busca_ativa=buscas.get(aluno.id),
        )
        for aluno in alunos
    ]

    if alerta is not None:
        itens = [item for item in itens if any(a.tipo == alerta for a in item.alertas)]
    elif somente_com_alerta:
        itens = [item for item in itens if item.alertas]

    itens.sort(key=lambda item: item.percentual if item.percentual is not None else 2)
    return itens


def resumo(sessao: Session, usuario: Usuario, *, turma_id: int | None = None) -> dict[str, Any]:
    """RF12 e RF13 - indicadores e a situação de cada turma."""
    itens = listar_alunos(sessao, usuario, turma_id=turma_id, limite=1000)
    total = len(itens)

    com_percentual = [item for item in itens if item.percentual is not None]
    media = (
        sum(item.percentual for item in com_percentual) / len(com_percentual)
        if com_percentual
        else None
    )

    def quantos(tipo: TipoAlerta) -> int:
        return sum(1 for item in itens if any(a.tipo == tipo for a in item.alertas))

    faixas_por_turma: dict[int, dict[str, int]] = {}
    nomes_das_turmas: dict[int, str] = {}
    for item in itens:
        if item.aluno.turma_id is None:
            continue
        faixas = faixas_por_turma.setdefault(
            item.aluno.turma_id, dict.fromkeys(FAIXAS + ("sem_dados",), 0)
        )
        faixas[faixa_de(item.percentual)] += 1
        if item.aluno.turma is not None:
            nomes_das_turmas[item.aluno.turma_id] = item.aluno.turma.nome_exibicao

    justificadas = sum(
        (item.retrato.faltas_justificadas_importadas or 0) for item in itens if item.retrato
    )

    ultima = sessao.scalar(
        select(Importacao)
        .where(
            Importacao.escola_id == usuario.escola_id,
            Importacao.situacao == SituacaoImportacao.APLICADA,
        )
        .order_by(Importacao.aplicada_em.desc())
        .limit(1)
    )

    return {
        "total_de_alunos": total,
        "com_dados": len(com_percentual),
        "frequencia_media": media,
        "abaixo_de_75": quantos(TipoAlerta.REPROVACAO_POR_FALTA),
        "conselho_tutelar": quantos(TipoAlerta.CONSELHO_TUTELAR),
        "busca_ativa": quantos(TipoAlerta.BUSCA_ATIVA),
        "pe_de_meia_em_risco": quantos(TipoAlerta.PE_DE_MEIA),
        "alerta_de_media": quantos(TipoAlerta.MEDIA),
        "faltas_justificadas": justificadas,
        "turmas": [
            {
                "turma_id": turma,
                "nome": nomes_das_turmas.get(turma, "Sem turma"),
                "faixas": faixas,
                "alunos": sum(faixas.values()),
            }
            for turma, faixas in sorted(
                faixas_por_turma.items(), key=lambda par: nomes_das_turmas.get(par[0], "")
            )
        ],
        "ultima_importacao": (
            {
                "id": ultima.id,
                "arquivo": ultima.arquivo_nome,
                "tipo": str(ultima.tipo),
                "aplicada_em": ultima.aplicada_em,
                "por": ultima.criado_por.nome if ultima.criado_por else None,
            }
            if ultima
            else None
        ),
    }


def ficha(sessao: Session, usuario: Usuario, aluno: Aluno) -> dict[str, Any]:
    """RF15 - números, alertas explicados, histórico e evolução."""
    retratos = list(
        sessao.scalars(
            select(FrequenciaSnapshot)
            .join(Importacao, Importacao.id == FrequenciaSnapshot.importacao_id)
            .where(
                FrequenciaSnapshot.aluno_id == aluno.id,
                Importacao.situacao == SituacaoImportacao.APLICADA,
            )
            .order_by(FrequenciaSnapshot.id)
        )
    )
    atual = retratos[-1] if retratos else None

    abertos = servico_de_alertas.abertos_do_aluno(sessao, aluno.id)
    historico = list(
        sessao.scalars(
            select(RegistroAluno)
            .where(RegistroAluno.aluno_id == aluno.id)
            .order_by(RegistroAluno.criado_em.desc())
            .limit(50)
        )
    )
    busca = sessao.scalar(
        select(BuscaAtiva)
        .where(BuscaAtiva.aluno_id == aluno.id)
        .order_by(BuscaAtiva.aberta_em.desc())
        .limit(1)
    )

    return {
        "aluno": aluno,
        "retrato": atual,
        "alertas": [
            {
                "tipo": str(alerta.tipo),
                "severidade": str(alerta.severidade),
                "explicacao": servico_de_alertas.EXPLICACAO.get(alerta.tipo, ""),
                "detalhe": alerta.detalhe,
                "aberto_em": alerta.aberto_em,
            }
            for alerta in abertos
        ],
        "evolucao": [
            {
                "importacao_id": retrato.importacao_id,
                "percentual": retrato.percentual_presenca,
                "faltas": retrato.faltas,
                "dias_letivos": retrato.dias_letivos,
            }
            for retrato in retratos
        ],
        "historico": historico,
        "busca_ativa": busca,
        "limite_conselho_tutelar": (
            regras.limite_faltas_conselho_tutelar(atual.dias_letivos)
            if atual and atual.dias_letivos
            else None
        ),
    }


def relacao_do_conselho_tutelar(sessao: Session, usuario: Usuario) -> list[dict[str, Any]]:
    """RF17 - quem passou do limite, com quantas faltas foram justificadas."""
    itens = listar_alunos(sessao, usuario, alerta=TipoAlerta.CONSELHO_TUTELAR, limite=1000)
    relacao = []
    for item in itens:
        retrato = item.retrato
        relacao.append(
            {
                "matricula": item.aluno.matricula,
                "nome": item.aluno.nome,
                "turma": item.aluno.turma.nome_exibicao if item.aluno.turma else "—",
                "dias_letivos": retrato.dias_letivos if retrato else None,
                "faltas": retrato.faltas if retrato else None,
                "faltas_justificadas": (
                    retrato.faltas_justificadas_importadas if retrato else None
                ),
                "percentual_presenca": item.percentual,
                "limite": (
                    regras.limite_faltas_conselho_tutelar(retrato.dias_letivos)
                    if retrato and retrato.dias_letivos
                    else None
                ),
            }
        )
    return relacao
