from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.perfis import Perfil
from app.core.tempo import agora_utc
from app.db.base import Base, ChavePrimaria, Criacao


class Usuario(Base, ChavePrimaria, Criacao):
    __tablename__ = "usuario"
    __table_args__ = (UniqueConstraint("escola_id", "email", name="uq_usuario_escola_email"),)

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(255), nullable=False)
    foto_url: Mapped[str | None] = mapped_column(String(512))

    perfil: Mapped[Perfil] = mapped_column(
        Enum(Perfil, native_enum=False, length=20, validate_strings=True),
        default=Perfil.PENDENTE,
        nullable=False,
        index=True,
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    #: Entrada por e-mail e senha. Fica vazio em quem só entra pelo Google.
    senha_hash: Mapped[str | None] = mapped_column(String(255))
    senha_definida_em: Mapped[datetime | None] = mapped_column(DateTime)

    #: Sobe de 1 em 1 quando o usuario pede para sair de todos os dispositivos (RF03).
    sessao_versao: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime, default=agora_utc, onupdate=agora_utc, nullable=False
    )
    aprovado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime)
    ultimo_acesso_em: Mapped[datetime | None] = mapped_column(DateTime)

    atribuicoes: Mapped[list["UsuarioTurma"]] = relationship(  # noqa: F821
        back_populates="usuario", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def tem_senha(self) -> bool:
        return bool(self.senha_hash)

    @property
    def pendente(self) -> bool:
        return self.perfil == Perfil.PENDENTE

    @property
    def ids_das_turmas(self) -> list[int]:
        return [atribuicao.turma_id for atribuicao in self.atribuicoes]
