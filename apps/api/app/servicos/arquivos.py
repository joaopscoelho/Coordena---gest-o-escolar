"""Quem alcança cada arquivo da escola (RF08, RF09).

A regra é a do Drive, e só: o compartilhamento está na pasta, e desce para tudo
que está dentro dela. O app nunca inventa permissão — ele lê a que existe e
mostra o que ela já permite. Por isso a função central é `papel_de`, e todo o
resto da aba Arquivos se apoia nela.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modelos.arquivo import (
    AlvoDaPermissao,
    Arquivo,
    PapelNoArquivo,
    PermissaoDeArquivo,
    TipoDeArquivo,
)
from app.modelos.turma import UsuarioTurma
from app.modelos.usuario import Usuario

#: Editor vence leitor quando a pessoa é alcançada por mais de um compartilhamento.
FORCA = {PapelNoArquivo.LEITOR: 1, PapelNoArquivo.EDITOR: 2}


def _turmas_de(sessao: Session, usuario: Usuario) -> set[int]:
    return set(
        sessao.scalars(
            select(UsuarioTurma.turma_id).where(UsuarioTurma.usuario_id == usuario.id)
        )
    )


def _alcanca(permissao: PermissaoDeArquivo, usuario: Usuario, turmas: set[int]) -> bool:
    if permissao.alvo == AlvoDaPermissao.EQUIPE:
        return True
    if permissao.alvo == AlvoDaPermissao.PESSOA:
        return permissao.pessoa_id == usuario.id
    if permissao.alvo == AlvoDaPermissao.PERFIL:
        return permissao.perfil == str(usuario.perfil)
    if permissao.alvo == AlvoDaPermissao.TURMA:
        return permissao.turma_id in turmas
    return False


def caminho_de(sessao: Session, arquivo: Arquivo) -> list[Arquivo]:
    """Da raiz até o arquivo, incluindo ele. Serve para a trilha e para herdar permissão."""
    caminho: list[Arquivo] = []
    atual: Arquivo | None = arquivo
    vistos: set[int] = set()
    while atual is not None and atual.id not in vistos:
        vistos.add(atual.id)
        caminho.append(atual)
        atual = sessao.get(Arquivo, atual.pasta_id) if atual.pasta_id else None
    caminho.reverse()
    return caminho


def caminho_que_vale(sessao: Session, arquivo: Arquivo) -> list[Arquivo]:
    """O trecho do caminho cujo compartilhamento alcança este arquivo.

    Vai da raiz até ele, cortado no item mais abaixo que não herda: dali para
    cima o compartilhamento deixa de valer.
    """
    caminho = caminho_de(sessao, arquivo)
    for posicao in range(len(caminho) - 1, -1, -1):
        if not caminho[posicao].herda_permissao:
            return caminho[posicao:]
    return caminho


def papel_de(
    sessao: Session, arquivo: Arquivo, usuario: Usuario, turmas: set[int] | None = None
) -> PapelNoArquivo | None:
    """O papel da pessoa neste arquivo, herdando da pasta. None quando não alcança."""
    if turmas is None:
        turmas = _turmas_de(sessao, usuario)
    melhor = 0
    for item in caminho_que_vale(sessao, arquivo):
        for permissao in item.permissoes:
            if _alcanca(permissao, usuario, turmas):
                melhor = max(melhor, FORCA[permissao.papel])
    if melhor == FORCA[PapelNoArquivo.EDITOR]:
        return PapelNoArquivo.EDITOR
    if melhor == FORCA[PapelNoArquivo.LEITOR]:
        return PapelNoArquivo.LEITOR
    return None


def enxerga(
    sessao: Session, arquivo: Arquivo, usuario: Usuario, turmas: set[int] | None = None
) -> bool:
    """Uma pasta aparece quando a pessoa alcança ela ou qualquer coisa dentro dela.

    É o que o Drive faz: a pasta "02 Secretaria" aparece para o professor que foi
    compartilhado só numa subpasta dela, senão ele não teria como chegar lá.
    """
    if turmas is None:
        turmas = _turmas_de(sessao, usuario)
    if papel_de(sessao, arquivo, usuario, turmas) is not None:
        return True
    if arquivo.tipo != TipoDeArquivo.PASTA:
        return False
    return any(enxerga(sessao, item, usuario, turmas) for item in itens_de(sessao, arquivo))


def itens_de(sessao: Session, pasta: Arquivo) -> list[Arquivo]:
    return list(
        sessao.scalars(
            select(Arquivo)
            .where(Arquivo.pasta_id == pasta.id)
            .order_by(Arquivo.tipo != TipoDeArquivo.PASTA, Arquivo.ordem, Arquivo.nome)
        )
    )


def raiz_da_escola(sessao: Session, escola_id: int) -> Arquivo | None:
    return sessao.scalar(
        select(Arquivo).where(Arquivo.escola_id == escola_id, Arquivo.pasta_id.is_(None))
    )


def quem_cuida(sessao: Session, arquivo: Arquivo) -> list[Usuario]:
    """Quem pode liberar acesso: quem é editor em algum ponto do caminho.

    Só entram pessoas nomeadas, porque um compartilhamento para "toda a equipe"
    não diz a quem pedir.
    """
    ids: list[int] = []
    for item in caminho_que_vale(sessao, arquivo):
        for permissao in item.permissoes:
            if (
                permissao.papel == PapelNoArquivo.EDITOR
                and permissao.alvo == AlvoDaPermissao.PESSOA
                and permissao.pessoa_id is not None
            ):
                ids.append(permissao.pessoa_id)
    if not ids:
        return []
    pessoas = sessao.scalars(select(Usuario).where(Usuario.id.in_(ids))).all()
    return sorted(pessoas, key=lambda pessoa: pessoa.nome)


def sem_acesso_na_conversa(
    sessao: Session, arquivo: Arquivo, membros: list[Usuario]
) -> list[Usuario]:
    """Quem, de um grupo, não abre este arquivo. Usado ao compartilhar numa conversa."""
    return [pessoa for pessoa in membros if papel_de(sessao, arquivo, pessoa) is None]
