"""Modelos do banco. Importar daqui garante que o Alembic veja todas as tabelas."""

from app.modelos.aluno import Aluno
from app.modelos.arquivo import (
    AlvoDaPermissao,
    Arquivo,
    PapelNoArquivo,
    PedidoDeAcesso,
    PermissaoDeArquivo,
    TipoDeArquivo,
)
from app.modelos.auditoria import Auditoria
from app.modelos.aviso import Aviso, PreferenciaNotificacao, PushInscricao, TipoAviso
from app.modelos.calendario import (
    Calendario,
    DiaDoCalendario,
    Evento,
    FaltaJustificada,
    MotivoLegal,
    Periodo,
    PublicoDoEvento,
    TipoDeDia,
    TipoDeEvento,
)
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
    "AlvoDaPermissao",
    "Arquivo",
    "PapelNoArquivo",
    "PedidoDeAcesso",
    "PermissaoDeArquivo",
    "TipoDeArquivo",
    "Alerta",
    "Aluno",
    "Anexo",
    "Auditoria",
    "Aviso",
    "BuscaAtiva",
    "Calendario",
    "Comunicado",
    "ComunicadoLeitura",
    "Conversa",
    "ConversaMembro",
    "DiaDoCalendario",
    "Escola",
    "Evento",
    "FaltaJustificada",
    "FrequenciaSnapshot",
    "Importacao",
    "MapeamentoColunas",
    "MotivoLegal",
    "Mensagem",
    "MensagemStatus",
    "PreferenciaNotificacao",
    "Periodo",
    "PublicoDoEvento",
    "PushInscricao",
    "RegistroAluno",
    "ResultadoBuscaAtiva",
    "Severidade",
    "SituacaoBuscaAtiva",
    "SituacaoImportacao",
    "TipoAlerta",
    "TipoDeDia",
    "TipoDeEvento",
    "TipoAviso",
    "TipoImportacao",
    "TipoRegistro",
    "TipoConversa",
    "TipoMensagem",
    "Turma",
    "Usuario",
    "UsuarioTurma",
]
