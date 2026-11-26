"""Modelos do banco. Importar daqui garante que o Alembic veja todas as tabelas."""

from app.modelos.aluno import Aluno
from app.modelos.auditoria import Auditoria
from app.modelos.aviso import Aviso, PreferenciaNotificacao, PushInscricao, TipoAviso
from app.modelos.conversa import Conversa, ConversaMembro, TipoConversa
from app.modelos.escola import Escola
from app.modelos.mensagem import (
    Anexo,
    Comunicado,
    ComunicadoLeitura,
    Mensagem,
    MensagemStatus,
    TipoMensagem,
)
from app.modelos.turma import Turma, UsuarioTurma
from app.modelos.usuario import Usuario

__all__ = [
    "Aluno",
    "Anexo",
    "Auditoria",
    "Aviso",
    "Comunicado",
    "ComunicadoLeitura",
    "Conversa",
    "ConversaMembro",
    "Escola",
    "Mensagem",
    "MensagemStatus",
    "PreferenciaNotificacao",
    "PushInscricao",
    "TipoAviso",
    "TipoConversa",
    "TipoMensagem",
    "Turma",
    "Usuario",
    "UsuarioTurma",
]
