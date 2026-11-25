"""Modelos do banco. Importar daqui garante que o Alembic veja todas as tabelas."""

from app.modelos.aluno import Aluno
from app.modelos.auditoria import Auditoria
from app.modelos.escola import Escola
from app.modelos.turma import Turma, UsuarioTurma
from app.modelos.usuario import Usuario

__all__ = ["Aluno", "Auditoria", "Escola", "Turma", "Usuario", "UsuarioTurma"]
