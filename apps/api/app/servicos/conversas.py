"""Montagem e acesso às conversas (RF04, RF05).

Quem participa de quê não é escolha livre: o canal de comunicados tem a equipe
toda, a conversa de uma turma vem da atribuição de aulas e a individual tem duas
pessoas. Só o grupo é montado à mão pela direção.
"""

from dataclasses import dataclass

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.perfis import PERFIS_TODAS_AS_TURMAS, Perfil
from app.core.tempo import agora_utc
from app.modelos.conversa import Conversa, ConversaMembro, TipoConversa
from app.modelos.mensagem import Mensagem
from app.modelos.turma import Turma, UsuarioTurma
from app.modelos.usuario import Usuario

NOME_DO_CANAL = "Comunicados da direção"


class SemAcessoAConversa(Exception):
    pass


class NaoPodePublicar(Exception):
    pass


@dataclass(slots=True)
class ConversaNaLista:
    conversa: Conversa
    nao_lidas: int
    ultima_mensagem: Mensagem | None
    fixada: bool
    silenciada: bool
    titulo: str


# ----------------------------------------------------------------- membros
def _adicionar(sessao: Session, conversa_id: int, usuario_ids: list[int]) -> list[int]:
    """Acrescenta quem ainda não está na conversa. Devolve os que entraram agora."""
    if not usuario_ids:
        return []
    ja_estao = set(
        sessao.scalars(
            select(ConversaMembro.usuario_id).where(
                ConversaMembro.conversa_id == conversa_id,
                ConversaMembro.usuario_id.in_(usuario_ids),
            )
        )
    )
    novos = [usuario_id for usuario_id in dict.fromkeys(usuario_ids) if usuario_id not in ja_estao]
    for usuario_id in novos:
        sessao.add(ConversaMembro(conversa_id=conversa_id, usuario_id=usuario_id))
    if novos:
        sessao.flush()
    return novos


def _usuarios_aprovados(sessao: Session, escola_id: int) -> list[int]:
    return list(
        sessao.scalars(
            select(Usuario.id).where(
                Usuario.escola_id == escola_id,
                Usuario.ativo.is_(True),
                Usuario.perfil != Perfil.PENDENTE,
            )
        )
    )


def _quem_participa_da_turma(sessao: Session, turma: Turma) -> list[int]:
    """Professores com aula na turma, mais quem acompanha todas as turmas."""
    professores = list(
        sessao.scalars(
            select(UsuarioTurma.usuario_id)
            .join(Usuario, Usuario.id == UsuarioTurma.usuario_id)
            .where(
                UsuarioTurma.turma_id == turma.id,
                Usuario.ativo.is_(True),
                Usuario.perfil != Perfil.PENDENTE,
            )
        )
    )
    acompanham = list(
        sessao.scalars(
            select(Usuario.id).where(
                Usuario.escola_id == turma.escola_id,
                Usuario.ativo.is_(True),
                Usuario.perfil.in_(PERFIS_TODAS_AS_TURMAS),
            )
        )
    )
    return list(dict.fromkeys(professores + acompanham))


# ----------------------------------------------------------------- criação
def garantir_canal(sessao: Session, escola_id: int) -> Conversa:
    """O canal de comunicados existe um por escola e inclui a equipe toda (RF05)."""
    canal = sessao.scalar(
        select(Conversa).where(Conversa.escola_id == escola_id, Conversa.tipo == TipoConversa.CANAL)
    )
    if canal is None:
        canal = Conversa(escola_id=escola_id, tipo=TipoConversa.CANAL, nome=NOME_DO_CANAL)
        sessao.add(canal)
        sessao.flush()
    _adicionar(sessao, canal.id, _usuarios_aprovados(sessao, escola_id))
    return canal


def garantir_conversa_da_turma(sessao: Session, turma: Turma) -> Conversa:
    conversa = sessao.scalar(
        select(Conversa).where(Conversa.tipo == TipoConversa.TURMA, Conversa.turma_id == turma.id)
    )
    if conversa is None:
        conversa = Conversa(
            escola_id=turma.escola_id,
            tipo=TipoConversa.TURMA,
            nome=f"Turma {turma.nome_exibicao}",
            turma_id=turma.id,
        )
        sessao.add(conversa)
        sessao.flush()
    _adicionar(sessao, conversa.id, _quem_participa_da_turma(sessao, turma))
    return conversa


def sincronizar_conversas(sessao: Session, usuario: Usuario) -> None:
    """Coloca a pessoa nas conversas a que ela tem direito.

    Roda na entrada e quando a direção muda perfil ou turmas: é o que faz o grupo
    da turma aparecer sozinho para quem passou a lecionar nela (RF05).
    """
    if usuario.pendente or not usuario.ativo:
        return

    garantir_canal(sessao, usuario.escola_id)

    if usuario.perfil in PERFIS_TODAS_AS_TURMAS:
        turmas = list(
            sessao.scalars(
                select(Turma).where(Turma.escola_id == usuario.escola_id, Turma.ativa.is_(True))
            )
        )
    else:
        turmas = list(
            sessao.scalars(
                select(Turma)
                .join(UsuarioTurma, UsuarioTurma.turma_id == Turma.id)
                .where(UsuarioTurma.usuario_id == usuario.id, Turma.ativa.is_(True))
            )
        )
    for turma in turmas:
        garantir_conversa_da_turma(sessao, turma)


def criar_grupo(sessao: Session, criador: Usuario, nome: str, membros: list[int]) -> Conversa:
    conversa = Conversa(
        escola_id=criador.escola_id,
        tipo=TipoConversa.GRUPO,
        nome=nome,
        criada_por_id=criador.id,
    )
    sessao.add(conversa)
    sessao.flush()
    _adicionar(sessao, conversa.id, [criador.id, *membros])
    return conversa


def abrir_individual(sessao: Session, usuario: Usuario, outro_id: int) -> Conversa:
    """Abre (ou reabre) a conversa de duas pessoas, sem criar duplicada."""
    outro = sessao.get(Usuario, outro_id)
    if outro is None or outro.escola_id != usuario.escola_id or outro.pendente:
        raise SemAcessoAConversa("Pessoa não encontrada na equipe da escola.")

    minhas = select(ConversaMembro.conversa_id).where(ConversaMembro.usuario_id == usuario.id)
    existente = sessao.scalar(
        select(Conversa)
        .join(ConversaMembro, ConversaMembro.conversa_id == Conversa.id)
        .where(
            Conversa.tipo == TipoConversa.INDIVIDUAL,
            Conversa.id.in_(minhas),
            ConversaMembro.usuario_id == outro_id,
        )
    )
    if existente is not None:
        return existente

    conversa = Conversa(
        escola_id=usuario.escola_id,
        tipo=TipoConversa.INDIVIDUAL,
        criada_por_id=usuario.id,
    )
    sessao.add(conversa)
    sessao.flush()
    _adicionar(sessao, conversa.id, [usuario.id, outro_id])
    return conversa


# ----------------------------------------------------------------- acesso
def obter_membro(sessao: Session, conversa_id: int, usuario: Usuario) -> ConversaMembro:
    membro = sessao.get(ConversaMembro, {"conversa_id": conversa_id, "usuario_id": usuario.id})
    if membro is None:
        raise SemAcessoAConversa("Você não participa desta conversa.")
    return membro


def exigir_acesso(
    sessao: Session, conversa_id: int, usuario: Usuario
) -> tuple[Conversa, ConversaMembro]:
    membro = obter_membro(sessao, conversa_id, usuario)
    conversa = sessao.get(Conversa, conversa_id)
    if conversa is None or conversa.escola_id != usuario.escola_id:
        raise SemAcessoAConversa("Conversa não encontrada.")
    return conversa, membro


def exigir_permissao_de_publicar(conversa: Conversa, usuario: Usuario) -> None:
    """No canal de comunicados, só a direção publica (RF05)."""
    if conversa.so_direcao_publica and usuario.perfil != Perfil.DIRECAO:
        raise NaoPodePublicar("Só a direção publica no canal de comunicados.")


def titulo_para(sessao: Session, conversa: Conversa, usuario: Usuario) -> str:
    """Conversa individual não tem nome: mostra o nome da outra pessoa."""
    if conversa.tipo != TipoConversa.INDIVIDUAL:
        return conversa.nome or "Conversa"
    outro = next(
        (membro.usuario for membro in conversa.membros if membro.usuario_id != usuario.id), None
    )
    return outro.nome if outro else "Conversa"


# ----------------------------------------------------------------- listagem
def contar_nao_lidas(sessao: Session, conversa_id: int, membro: ConversaMembro) -> int:
    condicoes = [
        Mensagem.conversa_id == conversa_id,
        Mensagem.removida_em.is_(None),
        or_(Mensagem.autor_id.is_(None), Mensagem.autor_id != membro.usuario_id),
    ]
    if membro.ultima_leitura_em is not None:
        condicoes.append(Mensagem.criada_em > membro.ultima_leitura_em)
    return int(sessao.scalar(select(func.count(Mensagem.id)).where(and_(*condicoes))) or 0)


def listar(
    sessao: Session,
    usuario: Usuario,
    *,
    q: str | None = None,
    tipo: TipoConversa | None = None,
    somente_nao_lidas: bool = False,
) -> list[ConversaNaLista]:
    """RF04 - lista ordenada por fixadas e depois pela última mensagem."""
    consulta = (
        select(Conversa, ConversaMembro)
        .join(ConversaMembro, ConversaMembro.conversa_id == Conversa.id)
        .where(ConversaMembro.usuario_id == usuario.id, Conversa.arquivada.is_(False))
    )
    if tipo is not None:
        consulta = consulta.where(Conversa.tipo == tipo)

    itens: list[ConversaNaLista] = []
    for conversa, membro in sessao.execute(consulta):
        titulo = titulo_para(sessao, conversa, usuario)
        if q and q.strip().lower() not in titulo.lower():
            continue
        nao_lidas = contar_nao_lidas(sessao, conversa.id, membro)
        if somente_nao_lidas and nao_lidas == 0:
            continue
        ultima = sessao.scalar(
            select(Mensagem)
            .where(Mensagem.conversa_id == conversa.id, Mensagem.removida_em.is_(None))
            .order_by(Mensagem.criada_em.desc(), Mensagem.id.desc())
            .limit(1)
        )
        itens.append(
            ConversaNaLista(
                conversa=conversa,
                nao_lidas=nao_lidas,
                ultima_mensagem=ultima,
                fixada=membro.fixada,
                silenciada=membro.silenciada,
                titulo=titulo,
            )
        )

    itens.sort(
        key=lambda item: (
            not item.fixada,
            -(item.conversa.ultima_mensagem_em or item.conversa.criado_em).timestamp(),
        )
    )
    return itens


def marcar_leitura(sessao: Session, membro: ConversaMembro) -> None:
    membro.ultima_leitura_em = agora_utc()
    sessao.add(membro)
