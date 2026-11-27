"""Faltas justificadas (RF19 a RF22).

Duas coisas valem a leitura antes de mexer aqui:

- **O motivo é dado de saúde.** Só direção, especialista e secretaria veem o
  motivo e o documento (RF21). O professor vê que existe justificativa, o período
  e, quando for o caso, o aviso de preparar atividades — nunca o porquê.
- **Justificar não apaga a falta.** Pela RN06 a falta continua contando na
  frequência; só as hipóteses da RN07 saem da conta. O sistema diz isso na cara
  de quem registra, porque é o engano mais comum na escola.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.perfis import PERFIS_MOTIVO_JUSTIFICATIVA, Perfil
from app.dominio import calendario as regras_do_calendario
from app.modelos.aluno import Aluno
from app.modelos.aviso import TipoAviso
from app.modelos.calendario import (
    SAI_DA_CONTA,
    Calendario,
    FaltaJustificada,
    MotivoLegal,
)
from app.modelos.conversa import Conversa, TipoConversa
from app.modelos.frequencia import FrequenciaSnapshot, RegistroAluno, TipoRegistro
from app.modelos.mensagem import TipoMensagem
from app.modelos.turma import UsuarioTurma
from app.modelos.usuario import Usuario
from app.servicos import avisos as servico_de_avisos
from app.servicos import calendario as servico_de_calendario
from app.servicos import mensagens as servico_de_mensagens

NOME_DO_MOTIVO: dict[MotivoLegal, str] = {
    MotivoLegal.EXERCICIOS_DOMICILIARES: "Exercícios domiciliares",
    MotivoLegal.GESTANTE: "Gestante",
    MotivoLegal.GUARDA_RELIGIOSA: "Guarda religiosa",
    MotivoLegal.SERVICO_MILITAR: "Serviço militar",
    MotivoLegal.ATESTADO: "Atestado médico",
    MotivoLegal.OBITO_NA_FAMILIA: "Óbito na família",
    MotivoLegal.OUTRO: "Outro",
}


class JustificativaInvalida(Exception):
    pass


@dataclass(slots=True)
class Aviso:
    """O que o sistema quer dizer a quem está registrando."""

    texto: str
    grave: bool = False


def pode_ver_motivo(usuario: Usuario) -> bool:
    """RF21 - motivo e documento são restritos."""
    return usuario.perfil in PERFIS_MOTIVO_JUSTIFICATIVA


def _conversa_da_turma(sessao: Session, aluno: Aluno) -> Conversa | None:
    if aluno.turma_id is None:
        return None
    return sessao.scalar(
        select(Conversa).where(
            Conversa.tipo == TipoConversa.TURMA, Conversa.turma_id == aluno.turma_id
        )
    )


def _professores_da_turma(sessao: Session, aluno: Aluno) -> list[int]:
    if aluno.turma_id is None:
        return []
    return list(
        sessao.scalars(
            select(UsuarioTurma.usuario_id)
            .join(Usuario, Usuario.id == UsuarioTurma.usuario_id)
            .where(
                UsuarioTurma.turma_id == aluno.turma_id,
                Usuario.ativo.is_(True),
                Usuario.perfil == Perfil.PROFESSOR,
            )
        )
    )


def conferir(
    sessao: Session,
    aluno: Aluno,
    *,
    inicio: date,
    fim: date,
    calendario: Calendario | None,
) -> tuple[int, list[Aviso]]:
    """Conta os dias letivos do período e levanta o que merece aviso (RF19, RF22)."""
    if fim < inicio:
        raise JustificativaInvalida("O fim do período tem de ser depois do início.")

    ja_existentes = sessao.scalars(
        select(FaltaJustificada).where(FaltaJustificada.aluno_id == aluno.id)
    )
    for outra in ja_existentes:
        if regras_do_calendario.periodos_se_sobrepoem(inicio, fim, outra.inicio, outra.fim):
            raise JustificativaInvalida(
                f"Já existe uma justificativa deste aluno de {outra.inicio:%d/%m} "
                f"a {outra.fim:%d/%m}."
            )

    avisos: list[Aviso] = []
    if calendario is None:
        dias_letivos = regras_do_calendario.contar_dias_letivos(inicio, fim)
        avisos.append(
            Aviso(
                "O calendário deste ano não está cadastrado, então contei só os dias de "
                "semana. Cadastre o calendário para a conta considerar feriados e recessos.",
            )
        )
    else:
        dias_letivos = servico_de_calendario.contar_dias_letivos(calendario, inicio, fim)

    if dias_letivos == 0:
        avisos.append(Aviso("Não há dia letivo nenhum neste período.", grave=True))

    # RF22 - período maior do que as faltas que a planilha registrou.
    retrato = sessao.scalar(
        select(FrequenciaSnapshot)
        .where(FrequenciaSnapshot.aluno_id == aluno.id)
        .order_by(FrequenciaSnapshot.id.desc())
        .limit(1)
    )
    if retrato is not None and retrato.faltas is not None and dias_letivos > retrato.faltas:
        avisos.append(
            Aviso(
                f"O período tem {dias_letivos} dias letivos, mas o aluno tem "
                f"{retrato.faltas} faltas registradas na última importação. Confira as datas.",
            )
        )
    return dias_letivos, avisos


def registrar(
    sessao: Session,
    aluno: Aluno,
    autor: Usuario,
    *,
    inicio: date,
    fim: date,
    motivo: MotivoLegal,
    detalhe: str | None = None,
    observacao: str | None = None,
    documento_anexo_id: int | None = None,
    calendario: Calendario | None = None,
) -> tuple[FaltaJustificada, list[Aviso]]:
    if not pode_ver_motivo(autor):
        raise JustificativaInvalida("Seu perfil não registra faltas justificadas.")

    dias_letivos, avisos = conferir(sessao, aluno, inicio=inicio, fim=fim, calendario=calendario)

    justificada = FaltaJustificada(
        aluno_id=aluno.id,
        inicio=inicio,
        fim=fim,
        dias_letivos=dias_letivos,
        motivo=motivo,
        detalhe=detalhe,
        observacao=observacao,
        documento_anexo_id=documento_anexo_id,
        criado_por_id=autor.id,
    )
    sessao.add(justificada)
    sessao.flush()

    sessao.add(
        RegistroAluno(
            aluno_id=aluno.id,
            tipo=TipoRegistro.JUSTIFICATIVA,
            texto=(
                f"Falta justificada de {inicio:%d/%m} a {fim:%d/%m} ({dias_letivos} dias letivos)."
            ),
            autor_id=autor.id,
        )
    )

    _avisar_professores(sessao, aluno, autor, justificada)

    if motivo not in SAI_DA_CONTA:
        avisos.append(
            Aviso(
                "Atenção: esta justificativa não tira a falta da conta de frequência. "
                "Pela legislação, só exercícios domiciliares, gestante, guarda religiosa "
                "e serviço militar saem do cálculo.",
            )
        )
    return justificada, avisos


def _avisar_professores(
    sessao: Session, aluno: Aluno, autor: Usuario, justificada: FaltaJustificada
) -> None:
    """RF20 - os professores sabem do período, nunca do motivo."""
    professores = _professores_da_turma(sessao, aluno)
    if not professores:
        return

    texto = (
        f"{aluno.nome} tem falta justificada de {justificada.inicio:%d/%m} "
        f"a {justificada.fim:%d/%m} ({justificada.dias_letivos} dias letivos)."
    )
    if justificada.motivo == MotivoLegal.EXERCICIOS_DOMICILIARES:
        texto += (
            " É caso de exercícios domiciliares: é preciso preparar atividades "
            "para o aluno fazer em casa (Decreto-Lei 1.044/1969)."
        )

    servico_de_avisos.criar(
        sessao,
        professores,
        tipo=TipoAviso.SISTEMA,
        titulo="Falta justificada",
        texto=texto,
        link={"aluno_id": aluno.id},
    )

    conversa = _conversa_da_turma(sessao, aluno)
    if conversa is not None:
        sessao.refresh(conversa)
        servico_de_mensagens.enviar(
            sessao,
            conversa,
            autor,
            tipo=TipoMensagem.REGISTRO,
            conteudo={"aluno_id": aluno.id, "texto": texto},
        )


def listar(sessao: Session, aluno_id: int) -> list[FaltaJustificada]:
    return list(
        sessao.scalars(
            select(FaltaJustificada)
            .where(FaltaJustificada.aluno_id == aluno_id)
            .order_by(FaltaJustificada.inicio.desc())
        )
    )


def como_o_usuario_ve(justificada: FaltaJustificada, usuario: Usuario) -> dict[str, Any]:
    """RF21 - o professor recebe o período, não o motivo."""
    comum = {
        "id": justificada.id,
        "inicio": justificada.inicio,
        "fim": justificada.fim,
        "dias_letivos": justificada.dias_letivos,
        "sai_da_conta": justificada.sai_da_conta,
        "criado_em": justificada.criado_em,
        "criado_por": justificada.criado_por.nome if justificada.criado_por else None,
        "exige_atividades": justificada.motivo == MotivoLegal.EXERCICIOS_DOMICILIARES,
    }
    if not pode_ver_motivo(usuario):
        return comum
    return {
        **comum,
        "motivo": str(justificada.motivo),
        "motivo_em_palavras": NOME_DO_MOTIVO.get(justificada.motivo, "Outro"),
        "base_legal": justificada.base_legal,
        "detalhe": justificada.detalhe,
        "observacao": justificada.observacao,
        "documento_anexo_id": justificada.documento_anexo_id,
    }
