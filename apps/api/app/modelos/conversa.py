from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.tempo import agora_utc
from app.db.base import Base, ChavePrimaria, Criacao


class TipoConversa(StrEnum):
    #: Canal de comunicados da direção: todos leem, só a direção publica (RF05).
    CANAL = "canal"
    #: Grupo livre da equipe, criado pela direção.
    GRUPO = "grupo"
    #: Grupo de uma turma, montado a partir da atribuição de aulas. Sem alunos.
    TURMA = "turma"
    #: Conversa entre duas pessoas.
    INDIVIDUAL = "individual"


class Conversa(Base, ChavePrimaria, Criacao):
    __tablename__ = "conversa"

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    tipo: Mapped[TipoConversa] = mapped_column(
        Enum(TipoConversa, native_enum=False, length=20, validate_strings=True),
        nullable=False,
        index=True,
    )
    nome: Mapped[str | None] = mapped_column(String(120))
    turma_id: Mapped[int | None] = mapped_column(ForeignKey("turma.id"), index=True)
    criada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    arquivada: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Mantido para ordenar a lista de conversas sem varrer as mensagens (RF04).
    ultima_mensagem_em: Mapped[datetime | None] = mapped_column(DateTime, index=True)

    membros: Mapped[list["ConversaMembro"]] = relationship(
        back_populates="conversa", cascade="all, delete-orphan", lazy="selectin"
    )
    turma: Mapped["Turma | None"] = relationship(lazy="joined")  # noqa: F821

    @property
    def ids_dos_membros(self) -> list[int]:
        return [membro.usuario_id for membro in self.membros]

    @property
    def so_direcao_publica(self) -> bool:
        return self.tipo == TipoConversa.CANAL


class ConversaMembro(Base):
    """Participação de uma pessoa numa conversa.

    `fixada` e `silenciada` são de cada pessoa, não da conversa: fixar no alto da
    lista é escolha de quem usa (ver docs/decisoes.md, D13).
    """

    __tablename__ = "conversa_membro"

    conversa_id: Mapped[int] = mapped_column(
        ForeignKey("conversa.id", ondelete="CASCADE"), primary_key=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True
    )
    ultima_leitura_em: Mapped[datetime | None] = mapped_column(DateTime)
    silenciada: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fixada: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    entrou_em: Mapped[datetime] = mapped_column(DateTime, default=agora_utc, nullable=False)

    conversa: Mapped["Conversa"] = relationship(back_populates="membros")
    usuario: Mapped["Usuario"] = relationship(lazy="joined")  # noqa: F821

    __table_args__ = (UniqueConstraint("conversa_id", "usuario_id", name="uq_conversa_membro"),)
