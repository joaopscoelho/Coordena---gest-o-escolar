from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ChavePrimaria, Criacao


class Turma(Base, ChavePrimaria, Criacao):
    __tablename__ = "turma"
    __table_args__ = (
        UniqueConstraint("escola_id", "codigo_externo", name="uq_turma_escola_codigo"),
    )

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    #: Codigo da turma nos sistemas da SEE-MG; e a chave usada nas importacoes (secao 7.1).
    codigo_externo: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    serie: Mapped[str] = mapped_column(String(16), nullable=False)
    etapa: Mapped[str] = mapped_column(String(16), nullable=False)
    numero: Mapped[int | None] = mapped_column(Integer)
    nome_exibicao: Mapped[str] = mapped_column(String(80), nullable=False)
    ano_letivo: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    ativa: Mapped[bool] = mapped_column(default=True, nullable=False)

    atribuicoes: Mapped[list["UsuarioTurma"]] = relationship(
        back_populates="turma", cascade="all, delete-orphan"
    )


class UsuarioTurma(Base):
    """Quem leciona onde. Define o que cada professor enxerga (RF18)."""

    __tablename__ = "usuario_turma"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True
    )
    turma_id: Mapped[int] = mapped_column(
        ForeignKey("turma.id", ondelete="CASCADE"), primary_key=True
    )
    disciplina: Mapped[str] = mapped_column(String(80), primary_key=True, default="")

    usuario: Mapped["Usuario"] = relationship(back_populates="atribuicoes")  # noqa: F821
    turma: Mapped["Turma"] = relationship(back_populates="atribuicoes", lazy="joined")
