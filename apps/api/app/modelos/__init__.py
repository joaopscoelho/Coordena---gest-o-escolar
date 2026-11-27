"""Modelos do banco. Importar daqui garante que o Alembic veja todas as tabelas."""

from app.modelos.aluno import Aluno
from app.modelos.auditoria import Auditoria
from app.modelos.aviso import Aviso, PreferenciaNotificacao, PushInscricao, TipoAviso
from app.modelos.conversa import Conversa, ConversaMembro, TipoConversa
from app.modelos.escola import Escola
from app.modelos.frequencia import (
    Alerta,
    BuscaAtiva,
    FrequenciaSnapshot,
    Importacao,
    MapeamentoColunas,
    RegistroAluno,
    ResultadoBuscaAtiva,
    Severidade,
    SituacaoBuscaAtiva,
    SituacaoImportacao,
    TipoAlerta,
    TipoImportacao,
    TipoRegistro,
)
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
    "Alerta",
    "Aluno",
    "Anexo",
    "Auditoria",
    "Aviso",
    "BuscaAtiva",
    "Comunicado",
    "ComunicadoLeitura",
    "Conversa",
    "ConversaMembro",
    "Escola",
    "FrequenciaSnapshot",
    "Importacao",
    "MapeamentoColunas",
    "Mensagem",
    "MensagemStatus",
    "PreferenciaNotificacao",
    "PushInscricao",
    "RegistroAluno",
    "ResultadoBuscaAtiva",
    "Severidade",
    "SituacaoBuscaAtiva",
    "SituacaoImportacao",
    "TipoAlerta",
    "TipoAviso",
    "TipoImportacao",
    "TipoRegistro",
    "TipoConversa",
    "TipoMensagem",
    "Turma",
    "Usuario",
    "UsuarioTurma",
]
