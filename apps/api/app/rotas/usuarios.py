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
from app.core import senha as cofre
from app.core.dependencias import UsuarioDaSessao
from app.core.perfis import PERFIS_ATRIBUIVEIS, Perfil
from app.core.tempo import agora_utc
from app.esquemas.comuns import (
    Mensagem,
    PessoaDaEquipe,
    SenhaDeOutraPessoa,
    UsuarioAtualizar,
    UsuarioResumo,
)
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


@rotas.get("/equipe", response_model=list[PessoaDaEquipe])
def equipe(sessao: SessaoBanco, usuario: UsuarioDaSessao) -> list[Usuario]:
    """Quem trabalha na escola, para abrir uma conversa.

    Vale para qualquer pessoa já liberada; devolve só nome, e-mail e perfil.
    Quem ainda está pendente não vê ninguém.
    """
    if usuario.pendente:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"codigo": "acesso_pendente", "mensagem": "O seu acesso ainda não foi liberado."},
        )
    return list(
        sessao.scalars(
            select(Usuario)
            .where(Usuario.ativo.is_(True), Usuario.perfil != Perfil.PENDENTE)
            .order_by(Usuario.nome)
        )
    )


@rotas.post(
    "/{usuario_id}/senha", response_model=Mensagem, dependencies=[Depends(exigir_csrf)]
)
def definir_senha_de_alguem(
    usuario_id: int,
    corpo: SenhaDeOutraPessoa,
    pedido: Request,
    sessao: SessaoBanco,
    quem_define: Usuario = so_direcao,
) -> Mensagem:
    """A direção define a senha de alguém da equipe, no primeiro acesso ou se a pessoa esquecer.

    A pessoa deve trocar a senha depois, em Minha conta. Definir a senha
    derruba as sessões abertas daquela pessoa.
    """
    alvo = sessao.get(Usuario, usuario_id)
    if alvo is None or not alvo.ativo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"codigo": "nao_encontrado", "mensagem": "Pessoa não encontrada."},
        )

    problema = cofre.problema(corpo.senha_nova, email=alvo.email, nome=alvo.nome)
    if problema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"codigo": "senha_fraca", "mensagem": problema},
        )

    alvo.senha_hash = cofre.criar_hash(corpo.senha_nova)
    alvo.senha_definida_em = agora_utc()
    alvo.sessao_versao += 1
    sessao.add(alvo)
    auditoria.registrar(
        sessao,
        usuario_id=quem_define.id,
        acao="senha_definida_pela_direcao",
        entidade="usuario",
        entidade_id=alvo.id,
        ip=endereco_do_pedido(pedido),
    )
    return Mensagem(
        mensagem=f"Senha definida para {alvo.nome}. Peça que a pessoa troque a senha em Minha conta."
    )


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
