"""Alunos. Nesta fase o cadastro vem da secretaria; na fase 2 vem da planilha."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select

from app.core import auditoria
from app.core.dependencias import (
    SessaoBanco,
    UsuarioAprovado,
    endereco_do_pedido,
    exigir_csrf,
    exigir_perfis,
    turmas_visiveis,
)
from app.core.perfis import Perfil
from app.esquemas.comuns import AlunoAtualizar, AlunoCriar, AlunoResumo
from app.modelos.aluno import Aluno
from app.modelos.turma import Turma
from app.modelos.usuario import Usuario

rotas = APIRouter(prefix="/alunos", tags=["alunos"])

quem_cadastra_aluno = Depends(exigir_perfis(Perfil.DIRECAO, Perfil.SECRETARIA))


def _turma_permitida(usuario: Usuario, turma_id: int | None) -> bool:
    permitidas = turmas_visiveis(usuario)
    if permitidas is None:
        return True
    return turma_id is not None and turma_id in permitidas


@rotas.get("", response_model=list[AlunoResumo])
def listar(
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    turma: int | None = None,
    q: str | None = None,
    limite: int = 200,
) -> list[Aluno]:
    """RF14 e RF18 - busca por nome ou matricula, respeitando as turmas do usuario."""
    consulta = (
        select(Aluno)
        .where(Aluno.escola_id == usuario.escola_id, Aluno.ativo.is_(True))
        .order_by(Aluno.nome)
        .limit(min(limite, 500))
    )
    permitidas = turmas_visiveis(usuario)
    if permitidas is not None:
        if not permitidas:
            return []
        consulta = consulta.where(Aluno.turma_id.in_(permitidas))
    if turma is not None:
        if not _turma_permitida(usuario, turma):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"codigo": "turma_fora_do_seu_acesso"},
            )
        consulta = consulta.where(Aluno.turma_id == turma)
    if q:
        termo = f"%{q.strip()}%"
        consulta = consulta.where(or_(Aluno.nome.like(termo), Aluno.matricula.like(termo)))
    return list(sessao.scalars(consulta))


@rotas.get("/{aluno_id}", response_model=AlunoResumo)
def ver(aluno_id: int, pedido: Request, sessao: SessaoBanco, usuario: UsuarioAprovado) -> Aluno:
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None or aluno.escola_id != usuario.escola_id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})
    if not _turma_permitida(usuario, aluno.turma_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail={"codigo": "turma_fora_do_seu_acesso"}
        )
    # Dado de menor: toda leitura de ficha fica registrada (LGPD).
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="aluno_consultado",
        entidade="aluno",
        entidade_id=aluno.id,
        ip=endereco_do_pedido(pedido),
    )
    return aluno


@rotas.post(
    "",
    response_model=AlunoResumo,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def criar(
    corpo: AlunoCriar,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_cadastra_aluno,
) -> Aluno:
    if corpo.turma_id is not None:
        turma = sessao.get(Turma, corpo.turma_id)
        if turma is None or turma.escola_id != usuario.escola_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"codigo": "turma_inexistente"},
            )

    ja_existe = sessao.scalar(
        select(Aluno).where(
            Aluno.escola_id == usuario.escola_id, Aluno.matricula == corpo.matricula
        )
    )
    if ja_existe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"codigo": "matricula_ja_cadastrada", "aluno_id": ja_existe.id},
        )

    aluno = Aluno(escola_id=usuario.escola_id, **corpo.model_dump())
    sessao.add(aluno)
    sessao.flush()
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="aluno_criado",
        entidade="aluno",
        entidade_id=aluno.id,
        dados={"matricula": aluno.matricula, "turma_id": aluno.turma_id},
        ip=endereco_do_pedido(pedido),
    )
    return aluno


@rotas.patch("/{aluno_id}", response_model=AlunoResumo, dependencies=[Depends(exigir_csrf)])
def atualizar(
    aluno_id: int,
    corpo: AlunoAtualizar,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_cadastra_aluno,
) -> Aluno:
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None or aluno.escola_id != usuario.escola_id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})
    mudancas = corpo.model_dump(exclude_unset=True)
    for campo, valor in mudancas.items():
        setattr(aluno, campo, valor)
    sessao.add(aluno)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="aluno_atualizado",
        entidade="aluno",
        entidade_id=aluno.id,
        dados=mudancas,
        ip=endereco_do_pedido(pedido),
    )
    return aluno
