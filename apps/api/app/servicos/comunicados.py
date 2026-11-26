"""Comunicados oficiais da direção (RF10, RF11)."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.perfis import Perfil
from app.core.tempo import agora_utc
from app.modelos.aviso import TipoAviso
from app.modelos.conversa import Conversa
from app.modelos.mensagem import Comunicado, ComunicadoLeitura, Mensagem, TipoMensagem
from app.modelos.usuario import Usuario
from app.servicos import avisos as servico_de_avisos
from app.servicos import conversas as servico_de_conversas
from app.servicos import mensagens as servico_de_mensagens
from app.servicos import push as servico_de_push


class ComunicadoInvalido(Exception):
    pass


@dataclass(slots=True)
class ComunicadoNaLista:
    mensagem: Mensagem
    comunicado: Comunicado
    confirmado: bool
    total_de_pessoas: int
    confirmacoes: int


def publicar(
    sessao: Session,
    autor: Usuario,
    *,
    titulo: str,
    texto: str,
    prazo: date | None = None,
    pede_confirmacao: bool = False,
    urgente: bool = False,
) -> Mensagem:
    """Publica no canal da direção e cria as pendências de confirmação."""
    if autor.perfil != Perfil.DIRECAO:
        raise ComunicadoInvalido("Só a direção publica comunicados.")
    if not titulo.strip() or not texto.strip():
        raise ComunicadoInvalido("Comunicado precisa de título e texto.")

    canal = servico_de_conversas.garantir_canal(sessao, autor.escola_id)
    sessao.refresh(canal)

    mensagem = servico_de_mensagens.enviar(
        sessao,
        canal,
        autor,
        tipo=TipoMensagem.COMUNICADO,
        conteudo={"texto": texto.strip()},
        avisar=False,
    )
    comunicado = Comunicado(
        mensagem_id=mensagem.id,
        titulo=titulo.strip(),
        prazo=prazo,
        pede_confirmacao=pede_confirmacao,
        urgente=urgente,
    )
    sessao.add(comunicado)

    destinatarios = [membro.usuario_id for membro in canal.membros if membro.usuario_id != autor.id]
    if pede_confirmacao:
        for usuario_id in destinatarios:
            sessao.add(ComunicadoLeitura(mensagem_id=mensagem.id, usuario_id=usuario_id))
    sessao.flush()

    servico_de_avisos.criar(
        sessao,
        destinatarios,
        tipo=TipoAviso.COMUNICADO,
        titulo=comunicado.titulo,
        texto=texto.strip()[:300],
        link={"conversa_id": canal.id, "mensagem_id": mensagem.id, "comunicado": True},
    )
    servico_de_push.enviar(
        sessao,
        destinatarios,
        titulo=f"Comunicado: {comunicado.titulo}",
        corpo=texto.strip()[:150],
        url="/comunicados",
        urgente=urgente,
    )
    return mensagem


def _carregar(sessao: Session, mensagem_id: int, escola_id: int) -> tuple[Mensagem, Comunicado]:
    mensagem = sessao.get(Mensagem, mensagem_id)
    if mensagem is None or mensagem.comunicado is None:
        raise ComunicadoInvalido("Comunicado não encontrado.")
    conversa = sessao.get(Conversa, mensagem.conversa_id)
    if conversa is None or conversa.escola_id != escola_id:
        raise ComunicadoInvalido("Comunicado não encontrado.")
    return mensagem, mensagem.comunicado


def listar(sessao: Session, usuario: Usuario) -> list[ComunicadoNaLista]:
    canal = servico_de_conversas.garantir_canal(sessao, usuario.escola_id)
    mensagens = list(
        sessao.scalars(
            select(Mensagem)
            .join(Comunicado, Comunicado.mensagem_id == Mensagem.id)
            .where(Mensagem.conversa_id == canal.id, Mensagem.removida_em.is_(None))
            .order_by(Mensagem.criada_em.desc())
            .limit(100)
        )
    )
    total_de_pessoas = max(len(canal.membros) - 1, 0)

    itens = []
    for mensagem in mensagens:
        leituras = list(
            sessao.scalars(
                select(ComunicadoLeitura).where(ComunicadoLeitura.mensagem_id == mensagem.id)
            )
        )
        minha = next((leitura for leitura in leituras if leitura.usuario_id == usuario.id), None)
        itens.append(
            ComunicadoNaLista(
                mensagem=mensagem,
                comunicado=mensagem.comunicado,
                confirmado=bool(minha and minha.confirmado_em),
                total_de_pessoas=total_de_pessoas,
                confirmacoes=sum(1 for leitura in leituras if leitura.confirmado_em is not None),
            )
        )
    return itens


def confirmar(sessao: Session, mensagem_id: int, usuario: Usuario) -> ComunicadoLeitura:
    mensagem, comunicado = _carregar(sessao, mensagem_id, usuario.escola_id)
    if not comunicado.pede_confirmacao:
        raise ComunicadoInvalido("Este comunicado não pede confirmação.")

    leitura = sessao.get(ComunicadoLeitura, {"mensagem_id": mensagem_id, "usuario_id": usuario.id})
    if leitura is None:
        leitura = ComunicadoLeitura(mensagem_id=mensagem_id, usuario_id=usuario.id)
        sessao.add(leitura)
    if leitura.confirmado_em is None:
        leitura.confirmado_em = agora_utc()
    sessao.flush()
    return leitura


def leituras(sessao: Session, mensagem_id: int, usuario: Usuario) -> dict:
    """RF11 - quem confirmou e quem ainda falta."""
    mensagem, comunicado = _carregar(sessao, mensagem_id, usuario.escola_id)
    linhas = list(
        sessao.scalars(
            select(ComunicadoLeitura).where(ComunicadoLeitura.mensagem_id == mensagem_id)
        )
    )
    return {
        "mensagem_id": mensagem_id,
        "titulo": comunicado.titulo,
        "pede_confirmacao": comunicado.pede_confirmacao,
        "prazo": comunicado.prazo,
        "confirmaram": [
            {
                "usuario_id": linha.usuario_id,
                "nome": linha.usuario.nome,
                "confirmado_em": linha.confirmado_em,
            }
            for linha in linhas
            if linha.confirmado_em is not None
        ],
        "faltam": [
            {
                "usuario_id": linha.usuario_id,
                "nome": linha.usuario.nome,
                "lembrado_em": linha.lembrado_em,
            }
            for linha in linhas
            if linha.confirmado_em is None
        ],
    }


def lembrar(sessao: Session, mensagem_id: int, autor: Usuario) -> int:
    """Manda lembrete só para quem ainda não confirmou (RF11)."""
    if autor.perfil != Perfil.DIRECAO:
        raise ComunicadoInvalido("Só a direção manda lembrete.")
    mensagem, comunicado = _carregar(sessao, mensagem_id, autor.escola_id)

    pendentes = list(
        sessao.scalars(
            select(ComunicadoLeitura).where(
                ComunicadoLeitura.mensagem_id == mensagem_id,
                ComunicadoLeitura.confirmado_em.is_(None),
            )
        )
    )
    if not pendentes:
        return 0

    agora = agora_utc()
    for leitura in pendentes:
        leitura.lembrado_em = agora
        sessao.add(leitura)

    ids = [leitura.usuario_id for leitura in pendentes]
    servico_de_avisos.criar(
        sessao,
        ids,
        tipo=TipoAviso.COMUNICADO,
        titulo=f"Lembrete: {comunicado.titulo}",
        texto="A direção pede a sua confirmação de leitura.",
        link={
            "conversa_id": mensagem.conversa_id,
            "mensagem_id": mensagem_id,
            "comunicado": True,
        },
    )
    servico_de_push.enviar(
        sessao,
        ids,
        titulo=f"Lembrete: {comunicado.titulo}",
        corpo="Falta a sua confirmação de leitura.",
        url="/comunicados",
        urgente=comunicado.urgente,
    )
    return len(pendentes)
