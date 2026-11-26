"""Comunicados oficiais (RF10, RF11)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core import auditoria
from app.core.dependencias import (
    SessaoBanco,
    UsuarioAprovado,
    endereco_do_pedido,
    exigir_csrf,
)
from app.esquemas import conversas as esquemas
from app.servicos import comunicados as servico
from app.servicos.comunicados import ComunicadoInvalido

rotas = APIRouter(prefix="/comunicados", tags=["comunicados"])


def _erro(erro: Exception, codigo: str = "comunicado_invalido", http: int = 422) -> HTTPException:
    return HTTPException(status_code=http, detail={"codigo": codigo, "mensagem": str(erro)})


@rotas.get("", response_model=list[esquemas.ComunicadoNaLista])
def listar(sessao: SessaoBanco, usuario: UsuarioAprovado) -> list[esquemas.ComunicadoNaLista]:
    return [
        esquemas.ComunicadoNaLista(
            mensagem_id=item.mensagem.id,
            titulo=item.comunicado.titulo,
            texto=item.mensagem.texto,
            prazo=item.comunicado.prazo,
            pede_confirmacao=item.comunicado.pede_confirmacao,
            urgente=item.comunicado.urgente,
            publicado_em=item.mensagem.criada_em,
            autor=(
                esquemas.PessoaResumo.model_validate(item.mensagem.autor)
                if item.mensagem.autor
                else None
            ),
            confirmado=item.confirmado,
            confirmacoes=item.confirmacoes,
            total_de_pessoas=item.total_de_pessoas,
        )
        for item in servico.listar(sessao, usuario)
    ]


@rotas.post(
    "",
    response_model=esquemas.ComunicadoNaLista,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def publicar(
    corpo: esquemas.PublicarComunicado,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
) -> esquemas.ComunicadoNaLista:
    try:
        mensagem = servico.publicar(
            sessao,
            usuario,
            titulo=corpo.titulo,
            texto=corpo.texto,
            prazo=corpo.prazo,
            pede_confirmacao=corpo.pede_confirmacao,
            urgente=corpo.urgente,
        )
    except ComunicadoInvalido as erro:
        raise _erro(erro, "sem_permissao", status.HTTP_403_FORBIDDEN) from erro

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="comunicado_publicado",
        entidade="mensagem",
        entidade_id=mensagem.id,
        dados={"titulo": corpo.titulo, "urgente": corpo.urgente},
        ip=endereco_do_pedido(pedido),
    )
    sessao.flush()
    item = next(item for item in servico.listar(sessao, usuario) if item.mensagem.id == mensagem.id)
    return esquemas.ComunicadoNaLista(
        mensagem_id=item.mensagem.id,
        titulo=item.comunicado.titulo,
        texto=item.mensagem.texto,
        prazo=item.comunicado.prazo,
        pede_confirmacao=item.comunicado.pede_confirmacao,
        urgente=item.comunicado.urgente,
        publicado_em=item.mensagem.criada_em,
        autor=esquemas.PessoaResumo.model_validate(usuario),
        confirmado=True,
        confirmacoes=item.confirmacoes,
        total_de_pessoas=item.total_de_pessoas,
    )


@rotas.post("/{mensagem_id}/confirmacao", dependencies=[Depends(exigir_csrf)])
def confirmar(mensagem_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    """A pessoa declara que leu e está ciente (RF11)."""
    try:
        leitura = servico.confirmar(sessao, mensagem_id, usuario)
    except ComunicadoInvalido as erro:
        raise _erro(erro) from erro
    return {"confirmado_em": leitura.confirmado_em}


@rotas.get("/{mensagem_id}/leituras", response_model=esquemas.LeiturasDoComunicado)
def leituras(
    mensagem_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado
) -> esquemas.LeiturasDoComunicado:
    from app.core.perfis import Perfil

    if usuario.perfil != Perfil.DIRECAO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "codigo": "sem_permissao",
                "mensagem": "Só a direção vê quem confirmou.",
            },
        )
    try:
        return esquemas.LeiturasDoComunicado.model_validate(
            servico.leituras(sessao, mensagem_id, usuario)
        )
    except ComunicadoInvalido as erro:
        raise _erro(erro, "nao_encontrado", status.HTTP_404_NOT_FOUND) from erro


@rotas.post("/{mensagem_id}/lembrete", dependencies=[Depends(exigir_csrf)])
def lembrete(mensagem_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    try:
        quantos = servico.lembrar(sessao, mensagem_id, usuario)
    except ComunicadoInvalido as erro:
        raise _erro(erro, "sem_permissao", status.HTTP_403_FORBIDDEN) from erro
    return {"lembrados": quantos}
