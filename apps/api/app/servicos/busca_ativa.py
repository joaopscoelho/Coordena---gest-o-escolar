"""Busca ativa: abrir, registrar contatos e encerrar (RF16).

Cada passo vira um registro no histórico do aluno e uma mensagem no grupo da
turma, para que a equipe acompanhe sem precisar perguntar.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tempo import agora_utc
from app.modelos.aluno import Aluno
from app.modelos.conversa import Conversa, TipoConversa
from app.modelos.frequencia import (
    Alerta,
    BuscaAtiva,
    RegistroAluno,
    ResultadoBuscaAtiva,
    SituacaoBuscaAtiva,
    TipoAlerta,
    TipoRegistro,
)
from app.modelos.mensagem import TipoMensagem
from app.modelos.usuario import Usuario
from app.servicos import mensagens as servico_de_mensagens

RESULTADO_EM_PALAVRAS = {
    ResultadoBuscaAtiva.RETORNOU: "o aluno voltou às aulas",
    ResultadoBuscaAtiva.TRANSFERIDO: "o aluno foi transferido",
    ResultadoBuscaAtiva.SEM_CONTATO: "não conseguimos contato com a família",
    ResultadoBuscaAtiva.CONSELHO_TUTELAR: "o caso foi encaminhado ao Conselho Tutelar",
    ResultadoBuscaAtiva.OUTRO: "encerrada",
}


class BuscaAtivaInvalida(Exception):
    pass


def _conversa_da_turma(sessao: Session, aluno: Aluno) -> Conversa | None:
    if aluno.turma_id is None:
        return None
    return sessao.scalar(
        select(Conversa).where(
            Conversa.tipo == TipoConversa.TURMA, Conversa.turma_id == aluno.turma_id
        )
    )


def publicar_no_grupo(sessao: Session, aluno: Aluno, autor: Usuario, texto: str) -> int | None:
    """RF16 - o registro vai para o grupo da turma."""
    conversa = _conversa_da_turma(sessao, aluno)
    if conversa is None:
        return None
    sessao.refresh(conversa)
    mensagem = servico_de_mensagens.enviar(
        sessao,
        conversa,
        autor,
        tipo=TipoMensagem.REGISTRO,
        conteudo={"aluno_id": aluno.id, "texto": texto},
    )
    return mensagem.id


def em_aberto(sessao: Session, aluno_id: int) -> BuscaAtiva | None:
    return sessao.scalar(
        select(BuscaAtiva).where(
            BuscaAtiva.aluno_id == aluno_id,
            BuscaAtiva.situacao != SituacaoBuscaAtiva.ENCERRADA,
        )
    )


def abrir(
    sessao: Session, aluno: Aluno, autor: Usuario, *, motivo: str | None = None
) -> BuscaAtiva:
    if em_aberto(sessao, aluno.id) is not None:
        raise BuscaAtivaInvalida("Já existe uma busca ativa aberta para este aluno.")

    busca = BuscaAtiva(
        aluno_id=aluno.id,
        aberta_por_id=autor.id,
        aberta_em=agora_utc(),
        motivo=motivo,
        situacao=SituacaoBuscaAtiva.ABERTA,
    )
    sessao.add(busca)
    sessao.flush()

    texto = f"Busca ativa aberta para {aluno.nome}." + (f" Motivo: {motivo}" if motivo else "")
    mensagem_id = publicar_no_grupo(sessao, aluno, autor, texto)
    sessao.add(
        RegistroAluno(
            aluno_id=aluno.id,
            tipo=TipoRegistro.BUSCA,
            texto=texto,
            autor_id=autor.id,
            busca_ativa_id=busca.id,
            mensagem_id=mensagem_id,
        )
    )
    return busca


def registrar_contato(
    sessao: Session, busca: BuscaAtiva, autor: Usuario, *, texto: str
) -> RegistroAluno:
    if busca.situacao == SituacaoBuscaAtiva.ENCERRADA:
        raise BuscaAtivaInvalida("Esta busca ativa já foi encerrada.")
    if not texto.strip():
        raise BuscaAtivaInvalida("Escreva o que aconteceu no contato.")

    busca.situacao = SituacaoBuscaAtiva.EM_CONTATO
    sessao.add(busca)

    aluno = busca.aluno
    mensagem_id = publicar_no_grupo(
        sessao, aluno, autor, f"Busca ativa de {aluno.nome}: {texto.strip()}"
    )
    registro = RegistroAluno(
        aluno_id=aluno.id,
        tipo=TipoRegistro.CONTATO,
        texto=texto.strip(),
        autor_id=autor.id,
        busca_ativa_id=busca.id,
        mensagem_id=mensagem_id,
    )
    sessao.add(registro)
    sessao.flush()
    return registro


def encerrar(
    sessao: Session,
    busca: BuscaAtiva,
    autor: Usuario,
    *,
    resultado: ResultadoBuscaAtiva,
    observacao: str | None = None,
) -> BuscaAtiva:
    if busca.situacao == SituacaoBuscaAtiva.ENCERRADA:
        raise BuscaAtivaInvalida("Esta busca ativa já foi encerrada.")

    busca.situacao = SituacaoBuscaAtiva.ENCERRADA
    busca.encerrada_em = agora_utc()
    busca.encerrada_por_id = autor.id
    busca.resultado = resultado
    busca.observacao_final = observacao
    sessao.add(busca)

    aluno = busca.aluno
    texto = f"Busca ativa de {aluno.nome} encerrada: {RESULTADO_EM_PALAVRAS[resultado]}."
    if observacao:
        texto += f" {observacao.strip()}"
    mensagem_id = publicar_no_grupo(sessao, aluno, autor, texto)
    sessao.add(
        RegistroAluno(
            aluno_id=aluno.id,
            tipo=TipoRegistro.BUSCA,
            texto=texto,
            autor_id=autor.id,
            busca_ativa_id=busca.id,
            mensagem_id=mensagem_id,
        )
    )

    # O aluno voltou: o alerta de busca ativa deixa de fazer sentido.
    if resultado in {ResultadoBuscaAtiva.RETORNOU, ResultadoBuscaAtiva.TRANSFERIDO}:
        alerta = sessao.scalar(
            select(Alerta).where(
                Alerta.aluno_id == aluno.id,
                Alerta.tipo == TipoAlerta.BUSCA_ATIVA,
                Alerta.resolvido_em.is_(None),
            )
        )
        if alerta is not None:
            alerta.resolvido_em = agora_utc()
            sessao.add(alerta)

    sessao.flush()
    return busca


def listar(sessao: Session, escola_id: int, *, abertas: bool = True) -> list[BuscaAtiva]:
    consulta = (
        select(BuscaAtiva)
        .join(Aluno, Aluno.id == BuscaAtiva.aluno_id)
        .where(Aluno.escola_id == escola_id)
        .order_by(BuscaAtiva.aberta_em.desc())
    )
    if abertas:
        consulta = consulta.where(BuscaAtiva.situacao != SituacaoBuscaAtiva.ENCERRADA)
    return list(sessao.scalars(consulta))
