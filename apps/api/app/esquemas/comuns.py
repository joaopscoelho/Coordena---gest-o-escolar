from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.perfis import Perfil


class Esquema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EscolaResumo(Esquema):
    id: int
    nome: str
    codigo_inep: str | None = None


class TurmaResumo(Esquema):
    id: int
    codigo_externo: str
    nome_exibicao: str
    serie: str
    etapa: str
    ano_letivo: int


class Turma(TurmaResumo):
    numero: int | None = None
    ativa: bool = True
    total_de_alunos: int | None = None


class TurmaCriar(BaseModel):
    """Aceita o codigo inteiro da planilha ou os campos separados."""

    codigo_turma: str | None = Field(
        default=None,
        description="Texto como vem na planilha, por exemplo '1º EM REG 5 - 2079510'.",
    )
    codigo_externo: str | None = None
    serie: str | None = None
    etapa: str | None = None
    numero: int | None = None
    nome_exibicao: str | None = None
    ano_letivo: int | None = None


class TurmaAtualizar(BaseModel):
    nome_exibicao: str | None = None
    ativa: bool | None = None


class AtribuicaoTurma(BaseModel):
    turma_id: int
    disciplina: str = ""


class AtribuicaoResumo(Esquema):
    turma: TurmaResumo
    disciplina: str


class UsuarioResumo(Esquema):
    id: int
    email: str
    nome: str
    perfil: Perfil
    ativo: bool
    foto_url: str | None = None
    criado_em: datetime
    ultimo_acesso_em: datetime | None = None
    atribuicoes: list[AtribuicaoResumo] = []


class UsuarioAtual(UsuarioResumo):
    escola: EscolaResumo
    capacidades: list[str] = []
    sessao_expira_em: datetime | None = None


class UsuarioAtualizar(BaseModel):
    perfil: Perfil | None = None
    ativo: bool | None = None
    turmas: list[AtribuicaoTurma] | None = None


class AlunoResumo(Esquema):
    id: int
    matricula: str
    nome: str
    turma: TurmaResumo | None = None
    participa_pe_de_meia: bool
    ativo: bool


class AlunoCriar(BaseModel):
    matricula: str
    nome: str
    turma_id: int | None = None
    participa_pe_de_meia: bool = False


class AlunoAtualizar(BaseModel):
    nome: str | None = None
    turma_id: int | None = None
    participa_pe_de_meia: bool | None = None
    ativo: bool | None = None


class EntradaGoogle(BaseModel):
    credencial: str = Field(min_length=20, description="ID token devolvido pelo Google.")


class EntradaDemonstracao(BaseModel):
    """Entrada sem Google, só no modo de demonstração."""

    email: str = Field(min_length=5, max_length=255)


class Mensagem(BaseModel):
    mensagem: str
