"""Central de avisos e notificações push (RF37, RF38)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update

from app.core.dependencias import SessaoBanco, UsuarioAprovado, exigir_csrf
from app.core.tempo import agora_utc
from app.esquemas import conversas as esquemas
from app.modelos.aviso import Aviso, PushInscricao
from app.servicos import avisos as servico
from app.servicos import push as servico_de_push

rotas = APIRouter(tags=["avisos"])


@rotas.get("/avisos", response_model=list[esquemas.Aviso])
def listar(
    sessao: SessaoBanco, usuario: UsuarioAprovado, apenas_nao_lidos: bool = False
) -> list[Aviso]:
    consulta = (
        select(Aviso)
        .where(Aviso.usuario_id == usuario.id)
        .order_by(Aviso.criado_em.desc())
        .limit(100)
    )
    if apenas_nao_lidos:
        consulta = consulta.where(Aviso.lido_em.is_(None))
    return list(sessao.scalars(consulta))


@rotas.get("/avisos/contagem")
def contagem(sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    return {"nao_lidos": servico.nao_lidos(sessao, usuario.id)}


@rotas.post("/avisos/lidos", dependencies=[Depends(exigir_csrf)])
def marcar_todos_lidos(sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    resultado = sessao.execute(
        update(Aviso)
        .where(Aviso.usuario_id == usuario.id, Aviso.lido_em.is_(None))
        .values(lido_em=agora_utc())
    )
    return {"marcados": resultado.rowcount or 0}


@rotas.post("/avisos/{aviso_id}/lido", dependencies=[Depends(exigir_csrf)])
def marcar_lido(aviso_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    aviso = sessao.get(Aviso, aviso_id)
    if aviso is None or aviso.usuario_id != usuario.id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})
    if aviso.lido_em is None:
        aviso.lido_em = agora_utc()
        sessao.add(aviso)
    return {"lido_em": aviso.lido_em}


@rotas.get("/push/chave-publica")
def chave_publica(usuario: UsuarioAprovado) -> dict:
    """O app precisa da chave pública VAPID para se inscrever."""
    return {"chave": servico_de_push.chave_publica(), "configurado": servico_de_push.configurado()}


@rotas.post(
    "/push/inscricoes", status_code=status.HTTP_201_CREATED, dependencies=[Depends(exigir_csrf)]
)
def inscrever(corpo: esquemas.InscricaoPush, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    existente = sessao.scalar(select(PushInscricao).where(PushInscricao.endpoint == corpo.endpoint))
    if existente is not None:
        existente.usuario_id = usuario.id
        existente.chaves_json = corpo.chaves
        existente.agente = corpo.agente
        existente.falhas = 0
        sessao.add(existente)
        inscricao = existente
    else:
        inscricao = PushInscricao(
            usuario_id=usuario.id,
            endpoint=corpo.endpoint,
            chaves_json=corpo.chaves,
            agente=corpo.agente,
        )
        sessao.add(inscricao)
    sessao.flush()
    servico_de_push.obter_preferencia(sessao, usuario.id)
    return {"id": inscricao.id}


@rotas.delete("/push/inscricoes", dependencies=[Depends(exigir_csrf)])
def cancelar_inscricao(endpoint: str, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    inscricao = sessao.scalar(
        select(PushInscricao).where(
            PushInscricao.endpoint == endpoint, PushInscricao.usuario_id == usuario.id
        )
    )
    if inscricao is not None:
        sessao.delete(inscricao)
    return {"removida": inscricao is not None}


@rotas.get("/push/preferencias", response_model=esquemas.PreferenciaDeNotificacao)
def ver_preferencias(sessao: SessaoBanco, usuario: UsuarioAprovado):
    return servico_de_push.obter_preferencia(sessao, usuario.id)


@rotas.put(
    "/push/preferencias",
    response_model=esquemas.PreferenciaDeNotificacao,
    dependencies=[Depends(exigir_csrf)],
)
def mudar_preferencias(
    corpo: esquemas.AtualizarPreferencia, sessao: SessaoBanco, usuario: UsuarioAprovado
):
    preferencia = servico_de_push.obter_preferencia(sessao, usuario.id)
    for campo, valor in corpo.model_dump(exclude_unset=True).items():
        setattr(preferencia, campo, valor)
    sessao.add(preferencia)
    sessao.flush()
    return preferencia
