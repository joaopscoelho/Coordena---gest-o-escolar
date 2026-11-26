"""Aprovacao de usuarios e atribuicao de turmas (RF02)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select

from app.core import auditoria
from app.core.dependencias import (
    SessaoBanco,
    endereco_do_pedido,
    exigir_csrf,
    exigir_perfis,
)
from app.core.perfis import PERFIS_ATRIBUIVEIS, Perfil
from app.core.tempo import agora_utc
from app.esquemas.comuns import UsuarioAtualizar, UsuarioResumo
from app.modelos.turma import Turma, UsuarioTurma
from app.modelos.usuario import Usuario
from app.servicos import conversas as servico_de_conversas

rotas = APIRouter(prefix="/usuarios", tags=["usuarios"])

so_direcao = Depends(exigir_perfis(Perfil.DIRECAO))


@rotas.get("", response_model=list[UsuarioResumo])
def listar(
    sessao: SessaoBanco,
    _: Usuario = so_direcao,
    perfil: Perfil | None = None,
    q: str | None = None,
    inativos: bool = False,
) -> list[Usuario]:
    consulta = select(Usuario).order_by(Usuario.perfil, Usuario.nome)
    if perfil:
        consulta = consulta.where(Usuario.perfil == perfil)
    if not inativos:
        consulta = consulta.where(Usuario.ativo.is_(True))
    if q:
        termo = f"%{q.strip()}%"
        consulta = consulta.where(or_(Usuario.nome.like(termo), Usuario.email.like(termo)))
    return list(sessao.scalars(consulta))


@rotas.get("/pendentes", response_model=list[UsuarioResumo])
def pendentes(sessao: SessaoBanco, _: Usuario = so_direcao) -> list[Usuario]:
    consulta = (
        select(Usuario)
        .where(Usuario.perfil == Perfil.PENDENTE, Usuario.ativo.is_(True))
        .order_by(Usuario.criado_em)
    )
    return list(sessao.scalars(consulta))


@rotas.patch("/{usuario_id}", response_model=UsuarioResumo, dependencies=[Depends(exigir_csrf)])
def atualizar(
    usuario_id: int,
    corpo: UsuarioAtualizar,
    pedido: Request,
    sessao: SessaoBanco,
    quem_aprova: Usuario = so_direcao,
) -> Usuario:
    """Define perfil, turmas e situacao de um usuario."""
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})

    antes = {"perfil": str(usuario.perfil), "ativo": usuario.ativo}

    if corpo.perfil is not None:
        if corpo.perfil not in PERFIS_ATRIBUIVEIS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "codigo": "perfil_invalido",
                    "mensagem": "Escolha direcao, especialista, secretaria ou professor.",
                },
            )
        era_pendente = usuario.pendente
        usuario.perfil = corpo.perfil
        if era_pendente:
            usuario.aprovado_por_id = quem_aprova.id
            usuario.aprovado_em = agora_utc()

    if corpo.ativo is not None:
        if usuario.id == quem_aprova.id and corpo.ativo is False:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "codigo": "nao_pode_se_desativar",
                    "mensagem": "Peca a outra pessoa da direcao para desativar o seu acesso.",
                },
            )
        usuario.ativo = corpo.ativo
        if not corpo.ativo:
            usuario.sessao_versao += 1  # derruba as sessoes abertas

    if corpo.turmas is not None:
        ids = [atribuicao.turma_id for atribuicao in corpo.turmas]
        existentes = set(
            sessao.scalars(
                select(Turma.id).where(Turma.id.in_(ids), Turma.escola_id == usuario.escola_id)
            )
        )
        faltando = sorted(set(ids) - existentes)
        if faltando:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"codigo": "turma_inexistente", "turmas": faltando},
            )
        usuario.atribuicoes.clear()
        sessao.flush()
        for atribuicao in corpo.turmas:
            sessao.add(
                UsuarioTurma(
                    usuario_id=usuario.id,
                    turma_id=atribuicao.turma_id,
                    disciplina=atribuicao.disciplina or "",
                )
            )

    sessao.add(usuario)
    sessao.flush()
    sessao.refresh(usuario)
    # Mudou perfil ou turmas: refaz a participacao nas conversas (RF05).
    servico_de_conversas.sincronizar_conversas(sessao, usuario)
    auditoria.registrar(
        sessao,
        usuario_id=quem_aprova.id,
        acao="usuario_atualizado",
        entidade="usuario",
        entidade_id=usuario.id,
        dados={
            "antes": antes,
            "depois": {"perfil": str(usuario.perfil), "ativo": usuario.ativo},
            "turmas": [atribuicao.turma_id for atribuicao in usuario.atribuicoes],
        },
        ip=endereco_do_pedido(pedido),
    )
    sessao.refresh(usuario)
    return usuario
