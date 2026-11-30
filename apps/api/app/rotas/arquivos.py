"""Arquivos da escola: navegação, quem tem acesso e pedidos (RF08, RF09)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from app.core import auditoria
from app.core.dependencias import (
    SessaoBanco,
    UsuarioDaSessao,
    endereco_do_pedido,
    exigir_csrf,
)
from app.core.perfis import Perfil
from app.core.tempo import agora_utc
from app.esquemas.arquivos import (
    AcessoDePessoa,
    ConteudoDaPasta,
    EstadoDoDrive,
    ItemDaPasta,
    Migalha,
    PedidoDeAcessoResumo,
    PedirAcesso,
)
from app.esquemas.comuns import Mensagem
from app.modelos.arquivo import (
    AlvoDaPermissao,
    Arquivo,
    PapelNoArquivo,
    PedidoDeAcesso,
    PermissaoDeArquivo,
    TipoDeArquivo,
)
from app.modelos.aviso import TipoAviso
from app.modelos.usuario import Usuario
from app.servicos import arquivos as servico
from app.servicos import avisos as servico_de_avisos

rotas = APIRouter(prefix="/arquivos", tags=["arquivos"])


def _nao_encontrado() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"codigo": "nao_encontrado", "mensagem": "Arquivo não encontrado."},
    )


@rotas.get("/estado", response_model=EstadoDoDrive)
def estado_do_drive(sessao: SessaoBanco, usuario: UsuarioDaSessao) -> EstadoDoDrive:
    """A sincronização com o Google Drive ainda não está ligada em nenhuma escola.

    Quando estiver, a conta conectada passa a vir daqui e as pastas abaixo
    deixam de ser as cadastradas no app.
    """
    raiz = servico.raiz_da_escola(sessao, usuario.escola_id)
    conectado = raiz is not None and raiz.id_no_drive is not None
    return EstadoDoDrive(
        conectado=conectado,
        conta=None,
        explicacao=(
            "As pastas abaixo estão no Coordena, com os mesmos compartilhamentos do Drive da "
            "escola. A sincronização automática com o Google Drive entra quando a SEE-MG "
            "liberar o app no Workspace da rede."
        ),
    )


def _resumo_de_pessoa(pessoa: Usuario) -> dict:
    return {
        "id": pessoa.id,
        "nome": pessoa.nome,
        "email": pessoa.email,
        "perfil": pessoa.perfil,
    }


@rotas.get("", response_model=ConteudoDaPasta)
def abrir_pasta(
    sessao: SessaoBanco,
    usuario: UsuarioDaSessao,
    pasta: int | None = None,
) -> ConteudoDaPasta:
    """O que esta pessoa enxerga dentro de uma pasta.

    Sem `pasta`, abre a raiz do Drive da escola. Itens que a pessoa não alcança
    de jeito nenhum não entram na lista, como no próprio Drive; o que aparece
    com cadeado é o arquivo dentro de uma pasta que ela enxerga.
    """
    if usuario.perfil == Perfil.PENDENTE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"codigo": "acesso_pendente", "mensagem": "O seu acesso ainda não foi liberado."},
        )

    atual = (
        sessao.get(Arquivo, pasta) if pasta else servico.raiz_da_escola(sessao, usuario.escola_id)
    )
    if atual is None or atual.escola_id != usuario.escola_id:
        raise _nao_encontrado()
    if atual.tipo != TipoDeArquivo.PASTA:
        raise _nao_encontrado()

    if not servico.enxerga(sessao, atual, usuario):
        raise _nao_encontrado()

    pendentes = set(
        sessao.scalars(
            select(PedidoDeAcesso.arquivo_id).where(
                PedidoDeAcesso.solicitante_id == usuario.id,
                PedidoDeAcesso.atendido_em.is_(None),
            )
        )
    )

    # Quem lê a pasta vê tudo que está dentro dela, inclusive o que não pode
    # abrir: aparece com cadeado, e é daí que sai o pedido de acesso. Quem só
    # está de passagem — alcança uma subpasta mas não esta — vê apenas o
    # caminho até lá, como no Drive.
    papel_aqui = servico.papel_de(sessao, atual, usuario)

    itens: list[ItemDaPasta] = []
    for item in servico.itens_de(sessao, atual):
        if papel_aqui is None and not servico.enxerga(sessao, item, usuario):
            continue
        papel = servico.papel_de(sessao, item, usuario)
        quantos = None
        if item.tipo == TipoDeArquivo.PASTA and servico.enxerga(sessao, item, usuario):
            quantos = sum(
                1
                for dentro in servico.itens_de(sessao, item)
                if servico.enxerga(sessao, dentro, usuario)
            )
        autor = sessao.get(Usuario, item.atualizado_por_id) if item.atualizado_por_id else None
        itens.append(
            ItemDaPasta(
                id=item.id,
                nome=item.nome,
                tipo=item.tipo,
                papel=papel,
                itens=quantos,
                atualizado_por=autor.nome if autor else None,
                atualizado_em=item.atualizado_em,
                pedido_pendente=item.id in pendentes,
            )
        )

    caminho = [Migalha(id=passo.id, nome=passo.nome) for passo in servico.caminho_de(sessao, atual)]

    acessos: list[AcessoDePessoa] = []
    if atual.pasta_id is not None:
        equipe = sessao.scalars(
            select(Usuario)
            .where(Usuario.ativo.is_(True), Usuario.perfil != Perfil.PENDENTE)
            .order_by(Usuario.nome)
        ).all()
        for pessoa in equipe:
            papel = servico.papel_de(sessao, atual, pessoa)
            acessos.append(
                AcessoDePessoa(
                    pessoa=_resumo_de_pessoa(pessoa),
                    papel=papel,
                    parcial=papel is None and servico.enxerga(sessao, atual, pessoa),
                )
            )

    return ConteudoDaPasta(
        pasta=Migalha(id=atual.id, nome=atual.nome),
        caminho=caminho,
        papel=papel_aqui,
        itens=itens,
        acessos=acessos,
        administradores=[
            _resumo_de_pessoa(pessoa) for pessoa in servico.quem_cuida(sessao, atual)
        ],
    )


@rotas.post(
    "/{arquivo_id}/pedido-de-acesso",
    response_model=Mensagem,
    dependencies=[Depends(exigir_csrf)],
)
def pedir_acesso(
    arquivo_id: int,
    corpo: PedirAcesso,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: UsuarioDaSessao,
) -> Mensagem:
    """Pede acesso a quem cuida da pasta. Quem já alcança o arquivo não precisa pedir."""
    arquivo = sessao.get(Arquivo, arquivo_id)
    if arquivo is None or arquivo.escola_id != usuario.escola_id:
        raise _nao_encontrado()

    if servico.papel_de(sessao, arquivo, usuario) is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"codigo": "ja_tem_acesso", "mensagem": "Você já tem acesso a este arquivo."},
        )

    ja_pediu = sessao.scalar(
        select(PedidoDeAcesso).where(
            PedidoDeAcesso.arquivo_id == arquivo_id,
            PedidoDeAcesso.solicitante_id == usuario.id,
            PedidoDeAcesso.atendido_em.is_(None),
        )
    )
    if ja_pediu is not None:
        return Mensagem(mensagem="Você já pediu acesso a este arquivo. Falta a liberação.")

    sessao.add(PedidoDeAcesso(arquivo_id=arquivo_id, solicitante_id=usuario.id))

    donos = servico.quem_cuida(sessao, arquivo)
    if not donos:
        donos = list(
            sessao.scalars(
                select(Usuario).where(Usuario.perfil == Perfil.DIRECAO, Usuario.ativo.is_(True))
            )
        )
    servico_de_avisos.criar(
        sessao,
        [dono.id for dono in donos if dono.id != usuario.id],
        tipo=TipoAviso.PEDIDO_ACESSO,
        titulo=f"{usuario.nome} pediu acesso a “{arquivo.nome}”",
        texto=corpo.motivo or None,
        link={"arquivo_id": arquivo.id, "pasta_id": arquivo.pasta_id},
    )
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="acesso_pedido",
        entidade="arquivo",
        entidade_id=arquivo.id,
        ip=endereco_do_pedido(pedido),
    )
    nomes = ", ".join(dono.nome for dono in donos) or "a direção"
    return Mensagem(mensagem=f"Pedido enviado para {nomes}.")


@rotas.get("/pedidos", response_model=list[PedidoDeAcessoResumo])
def pedidos_para_mim(sessao: SessaoBanco, usuario: UsuarioDaSessao) -> list[PedidoDeAcessoResumo]:
    """Pedidos de acesso a arquivos que esta pessoa pode liberar."""
    abertos = sessao.scalars(
        select(PedidoDeAcesso)
        .where(PedidoDeAcesso.atendido_em.is_(None))
        .order_by(PedidoDeAcesso.criado_em.desc())
    ).all()

    saida: list[PedidoDeAcessoResumo] = []
    for pedido in abertos:
        arquivo = pedido.arquivo
        if arquivo is None or arquivo.escola_id != usuario.escola_id:
            continue
        donos = servico.quem_cuida(sessao, arquivo)
        pode = usuario.perfil == Perfil.DIRECAO or any(dono.id == usuario.id for dono in donos)
        if not pode:
            continue
        solicitante = sessao.get(Usuario, pedido.solicitante_id)
        if solicitante is None:
            continue
        caminho = servico.caminho_de(sessao, arquivo)
        saida.append(
            PedidoDeAcessoResumo(
                id=pedido.id,
                arquivo_id=arquivo.id,
                arquivo_nome=arquivo.nome,
                caminho=" › ".join(passo.nome for passo in caminho[:-1]),
                solicitante=_resumo_de_pessoa(solicitante),
                criado_em=pedido.criado_em,
            )
        )
    return saida


@rotas.post(
    "/pedidos/{pedido_id}/liberar",
    response_model=Mensagem,
    dependencies=[Depends(exigir_csrf)],
)
def liberar_acesso(
    pedido_id: int,
    requisicao: Request,
    sessao: SessaoBanco,
    usuario: UsuarioDaSessao,
) -> Mensagem:
    """Dá leitura a quem pediu. Só quem cuida da pasta, ou a direção, pode fazer isso."""
    pedido = sessao.get(PedidoDeAcesso, pedido_id)
    if pedido is None or pedido.arquivo is None:
        raise _nao_encontrado()
    arquivo = pedido.arquivo
    if arquivo.escola_id != usuario.escola_id:
        raise _nao_encontrado()

    donos = servico.quem_cuida(sessao, arquivo)
    if usuario.perfil != Perfil.DIRECAO and not any(dono.id == usuario.id for dono in donos):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "codigo": "sem_permissao",
                "mensagem": "Só quem cuida desta pasta pode liberar o acesso.",
            },
        )

    if pedido.atendido_em is None:
        sessao.add(
            PermissaoDeArquivo(
                arquivo_id=arquivo.id,
                alvo=AlvoDaPermissao.PESSOA,
                pessoa_id=pedido.solicitante_id,
                papel=PapelNoArquivo.LEITOR,
            )
        )
        pedido.atendido_em = agora_utc()
        pedido.atendido_por_id = usuario.id
        sessao.add(pedido)

        servico_de_avisos.criar(
            sessao,
            [pedido.solicitante_id],
            tipo=TipoAviso.PEDIDO_ACESSO,
            titulo=f"{usuario.nome} liberou o seu acesso a “{arquivo.nome}”",
            texto="O arquivo já abre para você na aba Arquivos.",
            link={"arquivo_id": arquivo.id, "pasta_id": arquivo.pasta_id},
        )
        auditoria.registrar(
            sessao,
            usuario_id=usuario.id,
            acao="acesso_liberado",
            entidade="arquivo",
            entidade_id=arquivo.id,
            dados={"para": pedido.solicitante_id},
            ip=endereco_do_pedido(requisicao),
        )

    solicitante = sessao.get(Usuario, pedido.solicitante_id)
    nome = solicitante.nome if solicitante else "a pessoa"
    return Mensagem(mensagem=f"Acesso de leitura liberado para {nome}.")
