"""Perfis de acesso e o que cada um pode fazer (escopo, secao 4)."""

from enum import StrEnum


class Perfil(StrEnum):
    DIRECAO = "direcao"
    ESPECIALISTA = "especialista"
    SECRETARIA = "secretaria"
    PROFESSOR = "professor"
    PENDENTE = "pendente"


#: Perfis que a direcao pode atribuir a um usuario aprovado.
PERFIS_ATRIBUIVEIS = (Perfil.DIRECAO, Perfil.ESPECIALISTA, Perfil.SECRETARIA, Perfil.PROFESSOR)

#: Perfis que enxergam a frequencia de todas as turmas (RF18).
PERFIS_TODAS_AS_TURMAS = (Perfil.DIRECAO, Perfil.ESPECIALISTA, Perfil.SECRETARIA)

#: Perfis que podem ver motivo e documento de falta justificada (RF21, dado de saude).
PERFIS_MOTIVO_JUSTIFICATIVA = (Perfil.DIRECAO, Perfil.ESPECIALISTA, Perfil.SECRETARIA)

#: Capacidades enviadas ao front-end para ligar e desligar partes da interface.
CAPACIDADES: dict[Perfil, tuple[str, ...]] = {
    Perfil.DIRECAO: (
        "comunicados.publicar",
        "conversas.criar_grupo",
        "calendario.gerir",
        "planilhas.importar",
        "justificadas.registrar",
        "justificadas.ver_motivo",
        "busca_ativa.abrir",
        "conselho_tutelar.copiar",
        "arquivos.liberar_acesso",
        "usuarios.aprovar",
        "turmas.gerir",
        "frequencia.ver_todas_as_turmas",
    ),
    Perfil.ESPECIALISTA: (
        "justificadas.registrar",
        "justificadas.ver_motivo",
        "busca_ativa.abrir",
        "conselho_tutelar.copiar",
        "registros.criar",
        "frequencia.ver_todas_as_turmas",
    ),
    Perfil.SECRETARIA: (
        "planilhas.importar",
        "justificadas.registrar",
        "justificadas.ver_motivo",
        "turmas.gerir",
        "frequencia.ver_todas_as_turmas",
    ),
    Perfil.PROFESSOR: (
        "conversas.participar",
        "comunicados.confirmar_leitura",
        "registros.criar",
    ),
    Perfil.PENDENTE: (),
}


def capacidades(perfil: Perfil) -> list[str]:
    return list(CAPACIDADES.get(perfil, ()))


def ve_todas_as_turmas(perfil: Perfil) -> bool:
    return perfil in PERFIS_TODAS_AS_TURMAS
