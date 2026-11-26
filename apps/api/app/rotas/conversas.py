"""Conversas e mensagens (RF04 a RF07)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core import auditoria
from app.core.dependencias import (
    SessaoBanco,
    UsuarioAprovado,
    endereco_do_pedido,
    exigir_csrf,
)
from app.esquemas import conversas as esquemas
from app.modelos.conversa import TipoConversa
from app.modelos.mensagem import TipoMensagem
from app.servicos import conversas as servico
from app.servicos import mensagens as servico_de_mensagens
from app.servicos.conversas import NaoPodePublicar, SemAcessoAConversa
from app.servicos.mensagens import TIPOS_QUE_O_APP_ENVIA, ConteudoInvalido
from app.tempo_real import EVENTO_CONVERSA_ATUALIZADA, tempo_real

rotas = APIRouter(prefix="/conversas", tags=["conversas"])


def _nao_encontrada(erro: Exception) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"codigo": "conversa_sem_acesso", "mensagem": str(erro)},
    )


def _montar(item: servico.ConversaNaLista) -> esquemas.Conversa:
    return esquemas.Conversa(
        id=item.conversa.id,
        tipo=item.conversa.tipo,
        titulo=item.titulo,
        turma=item.conversa.turma,
        nao_lidas=item.nao_lidas,
        fixada=item.fixada,
        silenciada=item.silenciada,
        so_direcao_publica=item.conversa.so_direcao_publica,
        ultima_mensagem_em=item.conversa.ultima_mensagem_em,
        resumo_da_ultima=(
            servico_de_mensagens.resumir(item.ultima_mensagem, item.ultima_mensagem.autor)
            if item.ultima_mensagem
            else None
        ),
    )


@rotas.get("", response_model=list[esquemas.Conversa])
def listar(
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    q: str | None = None,
    tipo: TipoConversa | None = None,
    nao_lidas: bool = False,
) -> list[esquemas.Conversa]:
    """RF04 - a lista já vem ordenada por fixadas e última mensagem."""
    servico.sincronizar_conversas(sessao, usuario)
    itens = servico.listar(sessao, usuario, q=q, tipo=tipo, somente_nao_lidas=nao_lidas)
    return [_montar(item) for item in itens]


@rotas.post(
    "",
    response_model=esquemas.ConversaDetalhe,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def criar(
    corpo: esquemas.CriarConversa,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
) -> esquemas.ConversaDetalhe:
    """Grupo da equipe (só a direção) ou conversa individual (qualquer pessoa)."""
    from app.core.perfis import Perfil

    if corpo.tipo == TipoConversa.GRUPO:
        if usuario.perfil != Perfil.DIRECAO:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "codigo": "sem_permissao",
                    "mensagem": "Só a direção cria grupos da equipe.",
                },
            )
        if not corpo.nome or not corpo.nome.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"codigo": "nome_obrigatorio", "mensagem": "Dê um nome ao grupo."},
            )
        conversa = servico.criar_grupo(sessao, usuario, corpo.nome.strip(), corpo.membros)
    elif corpo.tipo == TipoConversa.INDIVIDUAL:
        if len(corpo.membros) != 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "codigo": "um_membro",
                    "mensagem": "Conversa individual é com uma pessoa.",
                },
            )
        try:
            conversa = servico.abrir_individual(sessao, usuario, corpo.membros[0])
        except SemAcessoAConversa as erro:
            raise _nao_encontrada(erro) from erro
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "codigo": "tipo_nao_criavel",
                "mensagem": "Canal e grupo de turma são criados pelo próprio sistema.",
            },
        )

    sessao.refresh(conversa)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="conversa_criada",
        entidade="conversa",
        entidade_id=conversa.id,
        dados={"tipo": str(conversa.tipo), "membros": conversa.ids_dos_membros},
        ip=endereco_do_pedido(pedido),
    )
    tempo_real.publicar(
        conversa.ids_dos_membros,
        EVENTO_CONVERSA_ATUALIZADA,
        {"conversa_id": conversa.id},
        sem=usuario.id,
    )
    return _detalhe(sessao, conversa, usuario)


def _detalhe(sessao, conversa, usuario) -> esquemas.ConversaDetalhe:
    membro = servico.obter_membro(sessao, conversa.id, usuario)
    return esquemas.ConversaDetalhe(
        id=conversa.id,
        tipo=conversa.tipo,
        titulo=servico.titulo_para(sessao, conversa, usuario),
        turma=conversa.turma,
        nao_lidas=servico.contar_nao_lidas(sessao, conversa.id, membro),
        fixada=membro.fixada,
        silenciada=membro.silenciada,
        so_direcao_publica=conversa.so_direcao_publica,
        ultima_mensagem_em=conversa.ultima_mensagem_em,
        membros=[item.usuario for item in conversa.membros],
    )


@rotas.get("/{conversa_id}", response_model=esquemas.ConversaDetalhe)
def ver(
    conversa_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado
) -> esquemas.ConversaDetalhe:
    try:
        conversa, _ = servico.exigir_acesso(sessao, conversa_id, usuario)
    except SemAcessoAConversa as erro:
        raise _nao_encontrada(erro) from erro
    return _detalhe(sessao, conversa, usuario)


@rotas.patch(
    "/{conversa_id}", response_model=esquemas.ConversaDetalhe, dependencies=[Depends(exigir_csrf)]
)
def atualizar(
    conversa_id: int,
    corpo: esquemas.AtualizarConversa,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
) -> esquemas.ConversaDetalhe:
    """Fixar e silenciar são escolhas de cada pessoa (RF04)."""
    try:
        conversa, membro = servico.exigir_acesso(sessao, conversa_id, usuario)
    except SemAcessoAConversa as erro:
        raise _nao_encontrada(erro) from erro

    for campo, valor in corpo.model_dump(exclude_unset=True).items():
        setattr(membro, campo, valor)
    sessao.add(membro)
    sessao.flush()
    return _detalhe(sessao, conversa, usuario)


@rotas.get("/{conversa_id}/mensagens", response_model=list[esquemas.Mensagem])
def mensagens(
    conversa_id: int,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    antes_de: int | None = None,
    limite: int = 50,
) -> list[esquemas.Mensagem]:
    try:
        servico.exigir_acesso(sessao, conversa_id, usuario)
    except SemAcessoAConversa as erro:
        raise _nao_encontrada(erro) from erro

    lista = servico_de_mensagens.listar(sessao, conversa_id, antes_de=antes_de, limite=limite)
    saida = []
    for mensagem in lista:
        esquema = esquemas.Mensagem.model_validate(mensagem)
        if mensagem.autor_id == usuario.id:
            resumo = servico_de_mensagens.resumo_de_status(sessao, mensagem.id)
            esquema.destinatarios = resumo["destinatarios"]
            esquema.entregues = resumo["entregues"]
            esquema.lidas = resumo["lidas"]
        saida.append(esquema)
    return saida


@rotas.post(
    "/{conversa_id}/mensagens",
    response_model=esquemas.Mensagem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def enviar(
    conversa_id: int,
    corpo: esquemas.EnviarMensagem,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
) -> esquemas.Mensagem:
    try:
        conversa, _ = servico.exigir_acesso(sessao, conversa_id, usuario)
        servico.exigir_permissao_de_publicar(conversa, usuario)
    except SemAcessoAConversa as erro:
        raise _nao_encontrada(erro) from erro
    except NaoPodePublicar as erro:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"codigo": "so_direcao_publica", "mensagem": str(erro)},
        ) from erro

    if corpo.tipo not in TIPOS_QUE_O_APP_ENVIA:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "codigo": "tipo_nao_permitido",
                "mensagem": "Este tipo de mensagem é escrito pelo próprio sistema.",
            },
        )

    try:
        mensagem = servico_de_mensagens.enviar(
            sessao, conversa, usuario, tipo=corpo.tipo, conteudo=corpo.conteudo()
        )
    except ConteudoInvalido as erro:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"codigo": "conteudo_invalido", "mensagem": str(erro)},
        ) from erro

    if corpo.tipo == TipoMensagem.REGISTRO:
        auditoria.registrar(
            sessao,
            usuario_id=usuario.id,
            acao="registro_sobre_aluno",
            entidade="aluno",
            entidade_id=mensagem.conteudo_json.get("aluno_id"),
            dados={"conversa_id": conversa.id, "mensagem_id": mensagem.id},
        )
    return esquemas.Mensagem.model_validate(mensagem)


@rotas.post("/{conversa_id}/leitura", dependencies=[Depends(exigir_csrf)])
def marcar_lida(conversa_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    """RF07 - marca as mensagens como lidas e avisa quem enviou."""
    try:
        conversa, membro = servico.exigir_acesso(sessao, conversa_id, usuario)
    except SemAcessoAConversa as erro:
        raise _nao_encontrada(erro) from erro
    quantas = servico_de_mensagens.marcar_lidas(sessao, conversa, membro)
    return {"marcadas": quantas}
