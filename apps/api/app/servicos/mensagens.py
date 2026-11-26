"""Envio e leitura de mensagens (RF06, RF07)."""

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.perfis import ve_todas_as_turmas
from app.core.tempo import agora_utc
from app.modelos.aluno import Aluno
from app.modelos.aviso import TipoAviso
from app.modelos.conversa import Conversa, ConversaMembro, TipoConversa
from app.modelos.mensagem import Anexo, Mensagem, MensagemStatus, TipoMensagem
from app.modelos.usuario import Usuario
from app.servicos import avisos as servico_de_avisos
from app.servicos import conversas as servico_de_conversas
from app.servicos import push as servico_de_push
from app.tempo_real import EVENTO_MENSAGEM_NOVA, EVENTO_MENSAGEM_STATUS, tempo_real

#: Tipos que o app pode enviar. Alerta e sistema são escritos pelo próprio servidor;
#: arquivo_drive entra na fase 4, junto da navegação no Drive.
TIPOS_QUE_O_APP_ENVIA = (TipoMensagem.TEXTO, TipoMensagem.ANEXO, TipoMensagem.REGISTRO)


class ConteudoInvalido(Exception):
    pass


def resumir(mensagem: Mensagem, autor: Usuario | None) -> str:
    quem = autor.nome.split(" ")[0] if autor else "Coordena"
    if mensagem.tipo == TipoMensagem.ANEXO:
        nome = (mensagem.conteudo_json or {}).get("nome") or "arquivo"
        return f"{quem} enviou {nome}"
    if mensagem.tipo == TipoMensagem.REGISTRO:
        return f"{quem} registrou algo sobre um aluno"
    texto = mensagem.texto.strip().replace("\n", " ")
    return f"{quem}: {texto[:120]}" if texto else f"{quem} enviou uma mensagem"


def _validar_registro(sessao: Session, autor: Usuario, conteudo: dict[str, Any]) -> dict[str, Any]:
    """Registro sobre aluno só vale se quem escreve enxerga a turma do aluno (RF18)."""
    aluno_id = conteudo.get("aluno_id")
    if not isinstance(aluno_id, int):
        raise ConteudoInvalido("Informe o aluno do registro.")
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None or aluno.escola_id != autor.escola_id:
        raise ConteudoInvalido("Aluno não encontrado.")
    if not ve_todas_as_turmas(autor.perfil) and aluno.turma_id not in autor.ids_das_turmas:
        raise ConteudoInvalido("Este aluno não está nas suas turmas.")
    texto = str(conteudo.get("texto") or "").strip()
    if not texto:
        raise ConteudoInvalido("Escreva o registro.")
    return {"aluno_id": aluno.id, "aluno_nome": aluno.nome, "texto": texto}


def _validar_anexo(sessao: Session, autor: Usuario, conteudo: dict[str, Any]) -> dict[str, Any]:
    anexo_id = conteudo.get("anexo_id")
    if not isinstance(anexo_id, int):
        raise ConteudoInvalido("Envie o arquivo antes de mandar a mensagem.")
    anexo = sessao.get(Anexo, anexo_id)
    if anexo is None or anexo.escola_id != autor.escola_id:
        raise ConteudoInvalido("Anexo não encontrado.")
    if anexo.mensagem_id is not None:
        raise ConteudoInvalido("Este anexo já foi enviado em outra mensagem.")
    if anexo.enviado_por_id != autor.id:
        raise ConteudoInvalido("Este anexo é de outra pessoa.")
    return {
        "anexo_id": anexo.id,
        "nome": anexo.nome,
        "tamanho": anexo.tamanho,
        "tipo_mime": anexo.tipo_mime,
        "texto": str(conteudo.get("texto") or "").strip(),
    }


def enviar(
    sessao: Session,
    conversa: Conversa,
    autor: Usuario | None,
    *,
    tipo: TipoMensagem = TipoMensagem.TEXTO,
    conteudo: dict[str, Any] | None = None,
    avisar: bool = True,
) -> Mensagem:
    """Grava a mensagem, acerta os status, avisa a conversa e dispara o push."""
    conteudo = dict(conteudo or {})

    if tipo == TipoMensagem.TEXTO:
        texto = str(conteudo.get("texto") or "").strip()
        if not texto:
            raise ConteudoInvalido("Escreva alguma coisa.")
        if len(texto) > 4000:
            raise ConteudoInvalido("Mensagem muito longa (limite de 4000 caracteres).")
        conteudo = {"texto": texto}
    elif tipo == TipoMensagem.REGISTRO and autor is not None:
        conteudo = _validar_registro(sessao, autor, conteudo)
    elif tipo == TipoMensagem.ANEXO and autor is not None:
        conteudo = _validar_anexo(sessao, autor, conteudo)

    mensagem = Mensagem(
        conversa_id=conversa.id,
        autor_id=autor.id if autor else None,
        tipo=tipo,
        conteudo_json=conteudo,
    )
    sessao.add(mensagem)
    sessao.flush()

    if tipo == TipoMensagem.ANEXO:
        anexo = sessao.get(Anexo, conteudo["anexo_id"])
        if anexo is not None:
            anexo.mensagem_id = mensagem.id
            sessao.add(anexo)

    conversa.ultima_mensagem_em = mensagem.criada_em
    sessao.add(conversa)

    autor_id = autor.id if autor else None
    destinatarios = [
        membro.usuario_id for membro in conversa.membros if membro.usuario_id != autor_id
    ]
    agora = agora_utc()
    for usuario_id in destinatarios:
        sessao.add(
            MensagemStatus(
                mensagem_id=mensagem.id,
                usuario_id=usuario_id,
                entregue_em=agora if tempo_real.esta_online(usuario_id) else None,
            )
        )
    sessao.flush()

    if avisar and destinatarios:
        titulo = servico_de_conversas.titulo_para(sessao, conversa, autor) if autor else "Coordena"
        resumo = resumir(mensagem, autor)
        nao_silenciados = [
            membro.usuario_id
            for membro in conversa.membros
            if membro.usuario_id in destinatarios and not membro.silenciada
        ]
        servico_de_avisos.criar(
            sessao,
            nao_silenciados,
            tipo=TipoAviso.MENSAGEM,
            titulo=titulo if conversa.tipo != TipoConversa.INDIVIDUAL else resumo,
            texto=resumo,
            link={"conversa_id": conversa.id, "mensagem_id": mensagem.id},
        )
        servico_de_push.enviar(
            sessao,
            nao_silenciados,
            titulo=titulo,
            corpo=resumo,
            url=f"/conversas/{conversa.id}",
        )

    tempo_real.publicar(
        [membro.usuario_id for membro in conversa.membros],
        EVENTO_MENSAGEM_NOVA,
        {
            "conversa_id": conversa.id,
            "mensagem_id": mensagem.id,
            "tipo": str(mensagem.tipo),
            "resumo": resumir(mensagem, autor),
        },
    )
    return mensagem


def listar(
    sessao: Session, conversa_id: int, *, antes_de: int | None = None, limite: int = 50
) -> list[Mensagem]:
    """Página de mensagens, da mais nova para a mais antiga (o app inverte)."""
    consulta = (
        select(Mensagem)
        .where(Mensagem.conversa_id == conversa_id, Mensagem.removida_em.is_(None))
        .order_by(Mensagem.id.desc())
        .limit(min(limite, 200))
    )
    if antes_de is not None:
        consulta = consulta.where(Mensagem.id < antes_de)
    return list(reversed(list(sessao.scalars(consulta))))


def marcar_lidas(sessao: Session, conversa: Conversa, membro: ConversaMembro) -> int:
    """Marca como lidas as mensagens dos outros e avisa quem enviou (RF07)."""
    pendentes = list(
        sessao.scalars(
            select(MensagemStatus.mensagem_id)
            .join(Mensagem, Mensagem.id == MensagemStatus.mensagem_id)
            .where(
                Mensagem.conversa_id == conversa.id,
                MensagemStatus.usuario_id == membro.usuario_id,
                MensagemStatus.lida_em.is_(None),
            )
        )
    )
    agora = agora_utc()
    if pendentes:
        sessao.execute(
            update(MensagemStatus)
            .where(
                MensagemStatus.usuario_id == membro.usuario_id,
                MensagemStatus.mensagem_id.in_(pendentes),
            )
            .values(lida_em=agora, entregue_em=agora)
        )
        autores = set(
            sessao.scalars(
                select(Mensagem.autor_id).where(
                    Mensagem.id.in_(pendentes), Mensagem.autor_id.is_not(None)
                )
            )
        )
        tempo_real.publicar(
            [autor for autor in autores if autor is not None],
            EVENTO_MENSAGEM_STATUS,
            {
                "conversa_id": conversa.id,
                "mensagens": pendentes,
                "por": membro.usuario_id,
                "situacao": "lida",
            },
        )

    servico_de_conversas.marcar_leitura(sessao, membro)
    return len(pendentes)


def resumo_de_status(sessao: Session, mensagem_id: int) -> dict[str, int]:
    """Quantos receberam e quantos leram, para o app mostrar um tique (RF07)."""
    linhas = list(
        sessao.scalars(select(MensagemStatus).where(MensagemStatus.mensagem_id == mensagem_id))
    )
    return {
        "destinatarios": len(linhas),
        "entregues": sum(1 for linha in linhas if linha.entregue_em is not None),
        "lidas": sum(1 for linha in linhas if linha.lida_em is not None),
    }
