"""Turmas da escola. O codigo externo e a chave das importacoes (secao 7.1)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select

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
from app.core.tempo import hoje_na_escola
from app.esquemas.comuns import Turma as TurmaEsquema
from app.esquemas.comuns import TurmaAtualizar, TurmaCriar
from app.modelos.aluno import Aluno
from app.modelos.turma import Turma
from app.modelos.usuario import Usuario
from app.servicos import conversas as servico_de_conversas
from app.servicos.turma_codigo import CodigoDeTurmaInvalido, ler_codigo_de_turma

rotas = APIRouter(prefix="/turmas", tags=["turmas"])

quem_gere_turmas = Depends(exigir_perfis(Perfil.DIRECAO, Perfil.SECRETARIA))


@rotas.get("", response_model=list[TurmaEsquema])
def listar(
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    ano: int | None = None,
    inativas: bool = False,
) -> list[TurmaEsquema]:
    """RF18 - o professor so ve as turmas em que leciona."""
    consulta = (
        select(Turma, func.count(Aluno.id))
        .outerjoin(Aluno, (Aluno.turma_id == Turma.id) & (Aluno.ativo.is_(True)))
        .where(Turma.escola_id == usuario.escola_id)
        .group_by(Turma.id)
        .order_by(Turma.ano_letivo.desc(), Turma.etapa, Turma.serie, Turma.numero)
    )
    consulta = consulta.where(Turma.ano_letivo == (ano or hoje_na_escola().year))
    if not inativas:
        consulta = consulta.where(Turma.ativa.is_(True))

    permitidas = turmas_visiveis(usuario)
    if permitidas is not None:
        if not permitidas:
            return []
        consulta = consulta.where(Turma.id.in_(permitidas))

    resultado = []
    for turma, total in sessao.execute(consulta):
        esquema = TurmaEsquema.model_validate(turma)
        esquema.total_de_alunos = total
        resultado.append(esquema)
    return resultado


@rotas.post(
    "",
    response_model=TurmaEsquema,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def criar(
    corpo: TurmaCriar,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_gere_turmas,
) -> TurmaEsquema:
    dados = corpo.model_dump()

    if corpo.codigo_turma:
        try:
            lido = ler_codigo_de_turma(corpo.codigo_turma)
        except CodigoDeTurmaInvalido as erro:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"codigo": "codigo_de_turma_invalido", "mensagem": str(erro)},
            ) from erro
        dados.update(
            codigo_externo=lido.codigo_externo,
            serie=lido.serie,
            etapa=lido.etapa,
            numero=lido.numero,
            nome_exibicao=corpo.nome_exibicao or lido.nome_exibicao,
        )

    faltando = [campo for campo in ("codigo_externo", "serie", "etapa") if not dados.get(campo)]
    if faltando:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "codigo": "campos_obrigatorios",
                "mensagem": "Informe o codigo da turma da planilha ou preencha os campos.",
                "campos": faltando,
            },
        )

    ja_existe = sessao.scalar(
        select(Turma).where(
            Turma.escola_id == usuario.escola_id,
            Turma.codigo_externo == dados["codigo_externo"],
        )
    )
    if ja_existe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "codigo": "turma_ja_cadastrada",
                "mensagem": f"A turma {ja_existe.nome_exibicao} ja esta cadastrada.",
                "turma_id": ja_existe.id,
            },
        )

    turma = Turma(
        escola_id=usuario.escola_id,
        codigo_externo=dados["codigo_externo"],
        serie=dados["serie"],
        etapa=dados["etapa"],
        numero=dados.get("numero"),
        nome_exibicao=dados.get("nome_exibicao")
        or f"{dados['serie']} {dados['etapa']} {dados.get('numero') or ''}".strip(),
        ano_letivo=dados.get("ano_letivo") or hoje_na_escola().year,
    )
    sessao.add(turma)
    sessao.flush()
    servico_de_conversas.garantir_conversa_da_turma(sessao, turma)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="turma_criada",
        entidade="turma",
        entidade_id=turma.id,
        dados={"codigo_externo": turma.codigo_externo, "nome": turma.nome_exibicao},
        ip=endereco_do_pedido(pedido),
    )
    return TurmaEsquema.model_validate(turma)


@rotas.patch("/{turma_id}", response_model=TurmaEsquema, dependencies=[Depends(exigir_csrf)])
def atualizar(
    turma_id: int,
    corpo: TurmaAtualizar,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_gere_turmas,
) -> TurmaEsquema:
    turma = sessao.get(Turma, turma_id)
    if turma is None or turma.escola_id != usuario.escola_id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})

    for campo, valor in corpo.model_dump(exclude_unset=True).items():
        setattr(turma, campo, valor)
    sessao.add(turma)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="turma_atualizada",
        entidade="turma",
        entidade_id=turma.id,
        dados=corpo.model_dump(exclude_unset=True),
        ip=endereco_do_pedido(pedido),
    )
    return TurmaEsquema.model_validate(turma)
