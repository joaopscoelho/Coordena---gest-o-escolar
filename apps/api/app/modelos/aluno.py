from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, ChavePrimaria, Criacao


class Aluno(Base, ChavePrimaria, Criacao):
    """Dados minimos do aluno (RF34: guardar so o necessario).

    Nao ha acesso de alunos nem de familias nesta fase (escopo, secao 12).
    """

    __tablename__ = "aluno"
    __table_args__ = (UniqueConstraint("escola_id", "matricula", name="uq_aluno_escola_matricula"),)

    escola_id: Mapped[int] = mapped_column(ForeignKey("escola.id"), nullable=False, index=True)
    matricula: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(255), nullable=False)
    turma_id: Mapped[int | None] = mapped_column(ForeignKey("turma.id"), index=True)
    participa_pe_de_meia: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    turma: Mapped["Turma | None"] = relationship(lazy="joined")  # noqa: F821
