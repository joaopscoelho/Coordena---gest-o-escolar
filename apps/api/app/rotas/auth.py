"""Entrada, saida e sessao (RF01 a RF03)."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select

from app.core import auditoria
from app.core.config import obter_config
from app.core.dependencias import (
    SessaoBanco,
    UsuarioDaSessao,
    endereco_do_pedido,
    exigir_csrf,
    marcar_acesso,
)
from app.core.limite_taxa import limite_entrada
from app.core.perfis import Perfil, capacidades
from app.core.seguranca import (
    COOKIE_SESSAO,
    criar_token_sessao,
    definir_cookies,
    gerar_token_csrf,
    ler_token_sessao,
    limpar_cookies,
)
from app.core.tempo import agora_utc
from app.esquemas.comuns import (
    EntradaDemonstracao,
    EntradaGoogle,
    EscolaResumo,
    Mensagem,
    UsuarioAtual,
    UsuarioResumo,
)
from app.modelos.escola import Escola
from app.modelos.usuario import Usuario
from app.servicos import conversas as servico_de_conversas
from app.servicos.google import (
    TokenGoogleInvalido,
    VerificadorGoogle,
    dominio_autorizado,
    obter_verificador,
)

rotas = APIRouter(tags=["conta"])

verificador_google = Depends(obter_verificador)


def _escola_da_instalacao(sessao: SessaoBanco) -> Escola:
    """Esta fase atende uma escola por instalacao (escopo, secao 13, fase 5)."""
    escola = sessao.scalar(select(Escola).order_by(Escola.id).limit(1))
    if escola is None:
        config = obter_config()
        escola = Escola(
            nome=config.escola_nome,
            codigo_inep=config.escola_inep or None,
            dominio_google=(config.lista_dominios or [None])[0],
            config_json={},
        )
        sessao.add(escola)
        sessao.flush()
    return escola


def _montar_usuario_atual(
    usuario: Usuario, escola: Escola, expira_em: datetime | None = None
) -> UsuarioAtual:
    """Junta o usuario, a escola e as capacidades do perfil num unico objeto."""
    base = UsuarioResumo.model_validate(usuario)
    return UsuarioAtual(
        **base.model_dump(),
        escola=EscolaResumo.model_validate(escola),
        capacidades=capacidades(usuario.perfil),
        sessao_expira_em=expira_em,
    )


@rotas.post("/auth/google", response_model=UsuarioAtual)
def entrar_com_google(
    corpo: EntradaGoogle,
    pedido: Request,
    resposta: Response,
    sessao: SessaoBanco,
    verificador: VerificadorGoogle = verificador_google,
) -> UsuarioAtual:
    """RF01 e RF02 - valida o ID token, bloqueia dominio de fora e cria o usuario."""
    endereco = endereco_do_pedido(pedido) or "desconhecido"
    if not limite_entrada.permitido(endereco):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "codigo": "muitas_tentativas",
                "mensagem": "Aguarde um minuto e tente de novo.",
            },
        )

    try:
        conta = verificador.verificar(corpo.credencial)
    except TokenGoogleInvalido as erro:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codigo": "token_invalido", "mensagem": "Nao consegui validar a sua conta."},
        ) from erro

    if not conta.email_verificado:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "codigo": "email_nao_verificado",
                "mensagem": "Este e-mail nao esta verificado.",
            },
        )

    if not dominio_autorizado(conta):
        auditoria.registrar(
            sessao,
            usuario_id=None,
            acao="entrada_recusada",
            entidade="usuario",
            dados={"email": conta.email, "motivo": "dominio_nao_autorizado"},
            ip=endereco,
        )
        # A tentativa recusada tem de sobreviver ao erro que vem a seguir.
        sessao.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "codigo": "dominio_nao_autorizado",
                "mensagem": "Use a sua conta institucional da escola.",
            },
        )

    escola = _escola_da_instalacao(sessao)

    usuario = sessao.scalar(select(Usuario).where(Usuario.google_sub == conta.sub))
    if usuario is None:
        usuario = sessao.scalar(
            select(Usuario).where(Usuario.escola_id == escola.id, Usuario.email == conta.email)
        )

    if usuario is None:
        primeiro_acesso = True
        perfil = (
            Perfil.DIRECAO
            if conta.email in obter_config().lista_emails_direcao
            else Perfil.PENDENTE
        )
        usuario = Usuario(
            escola_id=escola.id,
            google_sub=conta.sub,
            email=conta.email,
            nome=conta.nome,
            foto_url=conta.foto_url,
            perfil=perfil,
            aprovado_em=agora_utc() if perfil != Perfil.PENDENTE else None,
        )
        sessao.add(usuario)
        sessao.flush()
    else:
        primeiro_acesso = False
        usuario.google_sub = usuario.google_sub or conta.sub
        usuario.nome = conta.nome
        usuario.foto_url = conta.foto_url

    if not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"codigo": "usuario_inativo", "mensagem": "Este acesso foi desativado."},
        )

    marcar_acesso(sessao, usuario)
    # RF05 - o canal de comunicados e os grupos das turmas aparecem sozinhos.
    servico_de_conversas.sincronizar_conversas(sessao, usuario)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="entrada" if not primeiro_acesso else "primeiro_acesso",
        entidade="usuario",
        entidade_id=usuario.id,
        dados={"perfil": str(usuario.perfil)},
        ip=endereco,
    )

    token, expira_em = criar_token_sessao(usuario.id, usuario.sessao_versao)
    definir_cookies(resposta, token, gerar_token_csrf())
    return _montar_usuario_atual(usuario, escola, expira_em)


@rotas.post("/auth/demonstracao", response_model=UsuarioAtual)
def entrar_para_demonstracao(
    corpo: EntradaDemonstracao,
    pedido: Request,
    resposta: Response,
    sessao: SessaoBanco,
) -> UsuarioAtual:
    """Entrada sem Google, só para apresentar o sistema.

    Existe porque a liberação do app no Google Workspace da rede depende da
    SEE-MG (escopo, seção 11) e a escola precisa poder mostrar o produto antes
    disso. Três travas: a rota só existe com COORDENA_MODO_DEMONSTRACAO ligado,
    nunca responde em produção, e só aceita quem já está cadastrado — ela não
    cria conta nenhuma.
    """
    config = obter_config()
    if not config.modo_demonstracao or config.producao:
        # Em produção a rota nem admite existir.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail={"codigo": "nao_encontrado"}
        )

    escola = _escola_da_instalacao(sessao)
    usuario = sessao.scalar(
        select(Usuario).where(Usuario.escola_id == escola.id, Usuario.email == corpo.email.lower())
    )
    if usuario is None or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "codigo": "usuario_desconhecido",
                "mensagem": "Este e-mail não está cadastrado nesta instalação.",
            },
        )

    marcar_acesso(sessao, usuario)
    servico_de_conversas.sincronizar_conversas(sessao, usuario)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="entrada_demonstracao",
        entidade="usuario",
        entidade_id=usuario.id,
        dados={"perfil": str(usuario.perfil)},
        ip=endereco_do_pedido(pedido),
    )

    token, expira_em = criar_token_sessao(usuario.id, usuario.sessao_versao)
    definir_cookies(resposta, token, gerar_token_csrf())
    return _montar_usuario_atual(usuario, escola, expira_em)


@rotas.get("/auth/demonstracao/usuarios")
def usuarios_para_demonstracao(sessao: SessaoBanco) -> list[dict]:
    """Quem está disponível para entrar na demonstração."""
    config = obter_config()
    if not config.modo_demonstracao or config.producao:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail={"codigo": "nao_encontrado"}
        )
    pessoas = sessao.scalars(
        select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.perfil, Usuario.nome)
    )
    return [
        {"email": pessoa.email, "nome": pessoa.nome, "perfil": str(pessoa.perfil)}
        for pessoa in pessoas
    ]


@rotas.get("/me", response_model=UsuarioAtual)
def eu(pedido: Request, usuario: UsuarioDaSessao, sessao: SessaoBanco) -> UsuarioAtual:
    escola = sessao.get(Escola, usuario.escola_id)
    expira_em = None
    token = pedido.cookies.get(COOKIE_SESSAO)
    if token:
        corpo = ler_token_sessao(token)
        if corpo and corpo.get("exp"):
            expira_em = datetime.fromtimestamp(int(corpo["exp"]), tz=UTC)
    return _montar_usuario_atual(usuario, escola, expira_em)


@rotas.post("/auth/sair", response_model=Mensagem, dependencies=[Depends(exigir_csrf)])
def sair(resposta: Response) -> Mensagem:
    limpar_cookies(resposta)
    return Mensagem(mensagem="Sessao encerrada neste dispositivo.")


@rotas.post("/auth/sair-todos", response_model=Mensagem, dependencies=[Depends(exigir_csrf)])
def sair_de_todos(
    pedido: Request, resposta: Response, usuario: UsuarioDaSessao, sessao: SessaoBanco
) -> Mensagem:
    """RF03 - invalida as sessoes abertas em qualquer aparelho."""
    usuario.sessao_versao += 1
    sessao.add(usuario)
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="sair_de_todos",
        entidade="usuario",
        entidade_id=usuario.id,
        ip=endereco_do_pedido(pedido),
    )
    limpar_cookies(resposta)
    return Mensagem(mensagem="Saimos de todos os dispositivos.")
