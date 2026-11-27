"""Calendário letivo, eventos e faltas justificadas (RF19 a RF26)."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core import auditoria
from app.core.dependencias import (
    SessaoBanco,
    UsuarioAprovado,
    endereco_do_pedido,
    exigir_csrf,
    exigir_perfis,
)
from app.core.perfis import Perfil
from app.core.tempo import hoje_na_escola
from app.esquemas import calendario as esquemas
from app.modelos.aluno import Aluno
from app.modelos.calendario import Evento, TipoDeDia
from app.modelos.escola import Escola
from app.modelos.usuario import Usuario
from app.servicos import calendario as servico
from app.servicos import frequencia as servico_de_frequencia
from app.servicos import justificadas as servico_de_justificadas
from app.servicos.calendario import CalendarioInvalido
from app.servicos.justificadas import JustificativaInvalida

rotas = APIRouter(tags=["calendario"])

quem_gere_calendario = Depends(exigir_perfis(Perfil.DIRECAO))
quem_registra_justificativa = Depends(
    exigir_perfis(Perfil.DIRECAO, Perfil.ESPECIALISTA, Perfil.SECRETARIA)
)


def _erro(mensagem: str, codigo: str, http: int = status.HTTP_422_UNPROCESSABLE_CONTENT):
    return HTTPException(status_code=http, detail={"codigo": codigo, "mensagem": mensagem})


def _calendario(sessao, usuario: Usuario, ano: int, obrigatorio: bool = True):
    calendario = servico.obter(sessao, usuario.escola_id, ano)
    if calendario is None and obrigatorio:
        raise _erro(
            f"O calendário de {ano} ainda não foi cadastrado.",
            "sem_calendario",
            status.HTTP_404_NOT_FOUND,
        )
    return calendario


@rotas.get("/calendario/{ano}", response_model=esquemas.ResumoDoCalendario)
def ver(ano: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    """RF25 - contagem de dias letivos do ano, por período, com o alerta dos 200."""
    return servico.resumo(sessao, _calendario(sessao, usuario, ano))


@rotas.post(
    "/calendario",
    response_model=esquemas.ResumoDoCalendario,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def criar(
    corpo: esquemas.CriarCalendario,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_gere_calendario,
) -> dict:
    escola = sessao.get(Escola, usuario.escola_id)
    try:
        calendario = servico.criar(
            sessao,
            escola,
            ano=corpo.ano,
            inicio=corpo.inicio,
            fim=corpo.fim,
            periodos=[periodo.model_dump() for periodo in corpo.periodos],
        )
    except CalendarioInvalido as erro:
        raise _erro(str(erro), "calendario_invalido") from erro

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="calendario_criado",
        entidade="calendario",
        entidade_id=calendario.id,
        dados={"ano": corpo.ano},
        ip=endereco_do_pedido(pedido),
    )
    return servico.resumo(sessao, calendario)


@rotas.post(
    "/calendario/{ano}/dias",
    response_model=esquemas.ResumoDoCalendario,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def marcar_dia(
    ano: int,
    corpo: esquemas.MarcarDia,
    sessao: SessaoBanco,
    usuario: Usuario = quem_gere_calendario,
) -> dict:
    """RF23 - feriado, recesso, dia sem aula ou sábado letivo."""
    calendario = _calendario(sessao, usuario, ano)
    try:
        servico.marcar_dia(
            sessao,
            calendario,
            inicio=corpo.inicio,
            fim=corpo.fim or corpo.inicio,
            nome=corpo.nome,
            tipo=corpo.tipo,
        )
    except CalendarioInvalido as erro:
        raise _erro(str(erro), "dia_invalido") from erro
    return servico.resumo(sessao, calendario)


@rotas.delete("/calendario/{ano}/dias/{dia_id}", dependencies=[Depends(exigir_csrf)])
def apagar_dia(
    ano: int, dia_id: int, sessao: SessaoBanco, usuario: Usuario = quem_gere_calendario
) -> dict:
    from app.modelos.calendario import DiaDoCalendario

    calendario = _calendario(sessao, usuario, ano)
    dia = sessao.get(DiaDoCalendario, dia_id)
    if dia is None or dia.calendario_id != calendario.id:
        raise _erro("Dia não encontrado.", "nao_encontrado", status.HTTP_404_NOT_FOUND)
    sessao.delete(dia)
    return {"removido": True}


@rotas.get("/calendario/{ano}/eventos", response_model=list[esquemas.EventoResumo])
def eventos(
    ano: int,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    de: date | None = None,
    ate: date | None = None,
) -> list[Evento]:
    calendario = _calendario(sessao, usuario, ano)
    inicio = de or calendario.inicio
    fim = ate or calendario.fim
    return servico.eventos_do_periodo(sessao, calendario, inicio, fim)


@rotas.post(
    "/calendario/{ano}/eventos",
    response_model=esquemas.EventoResumo,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def criar_evento(
    ano: int,
    corpo: esquemas.CriarEvento,
    sessao: SessaoBanco,
    usuario: Usuario = quem_gere_calendario,
) -> Evento:
    """RF24 - evento com público e opção de avisar no canal de comunicados."""
    calendario = _calendario(sessao, usuario, ano)
    try:
        return servico.criar_evento(
            sessao,
            calendario,
            usuario,
            titulo=corpo.titulo,
            tipo=corpo.tipo,
            inicio=corpo.inicio,
            fim=corpo.fim,
            hora=corpo.hora,
            descricao=corpo.descricao,
            publico=corpo.publico,
            avisar_no_canal=corpo.avisar_no_canal,
        )
    except CalendarioInvalido as erro:
        raise _erro(str(erro), "evento_invalido") from erro


@rotas.delete("/calendario/{ano}/eventos/{evento_id}", dependencies=[Depends(exigir_csrf)])
def apagar_evento(
    ano: int, evento_id: int, sessao: SessaoBanco, usuario: Usuario = quem_gere_calendario
) -> dict:
    calendario = _calendario(sessao, usuario, ano)
    evento = sessao.get(Evento, evento_id)
    if evento is None or evento.calendario_id != calendario.id:
        raise _erro("Evento não encontrado.", "nao_encontrado", status.HTTP_404_NOT_FOUND)
    sessao.delete(evento)
    return {"removido": True}


@rotas.post("/calendario/{ano}/avisos", dependencies=[Depends(exigir_csrf)])
def avisar_proximos(ano: int, sessao: SessaoBanco, usuario: Usuario = quem_gere_calendario) -> dict:
    """RF26 - dispara os avisos dos eventos dos próximos dias."""
    calendario = _calendario(sessao, usuario, ano)
    return {"eventos_avisados": servico.avisar_eventos_proximos(sessao, calendario)}


# ------------------------------------------------------------ justificadas
def _aluno_permitido(sessao, usuario: Usuario, aluno_id: int) -> Aluno:
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None or aluno.escola_id != usuario.escola_id:
        raise _erro("Aluno não encontrado.", "nao_encontrado", status.HTTP_404_NOT_FOUND)
    permitidas = servico_de_frequencia.turmas_permitidas(sessao, usuario)
    if permitidas is not None and aluno.turma_id not in permitidas:
        raise _erro(
            "Este aluno não está nas suas turmas.",
            "turma_fora_do_seu_acesso",
            status.HTTP_403_FORBIDDEN,
        )
    return aluno


@rotas.post(
    "/faltas-justificadas/conferir",
    response_model=esquemas.ConferenciaDaJustificativa,
    dependencies=[Depends(exigir_csrf)],
)
def conferir(
    corpo: esquemas.ConferirJustificativa,
    sessao: SessaoBanco,
    usuario: Usuario = quem_registra_justificativa,
) -> dict:
    """RF19 e RF22 - conta os dias letivos e avisa antes de gravar."""
    aluno = _aluno_permitido(sessao, usuario, corpo.aluno_id)
    calendario = servico.obter(sessao, usuario.escola_id, corpo.inicio.year)
    try:
        dias, avisos = servico_de_justificadas.conferir(
            sessao, aluno, inicio=corpo.inicio, fim=corpo.fim, calendario=calendario
        )
    except JustificativaInvalida as erro:
        raise _erro(str(erro), "periodo_invalido") from erro
    return {
        "dias_letivos": dias,
        "avisos": [{"texto": aviso.texto, "grave": aviso.grave} for aviso in avisos],
    }


@rotas.post(
    "/alunos/{aluno_id}/faltas-justificadas",
    response_model=esquemas.JustificativaRegistrada,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def registrar(
    aluno_id: int,
    corpo: esquemas.RegistrarJustificativa,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_registra_justificativa,
) -> dict:
    aluno = _aluno_permitido(sessao, usuario, aluno_id)
    calendario = servico.obter(sessao, usuario.escola_id, corpo.inicio.year)
    try:
        justificada, avisos = servico_de_justificadas.registrar(
            sessao,
            aluno,
            usuario,
            inicio=corpo.inicio,
            fim=corpo.fim,
            motivo=corpo.motivo,
            detalhe=corpo.detalhe,
            observacao=corpo.observacao,
            documento_anexo_id=corpo.documento_anexo_id,
            calendario=calendario,
        )
    except JustificativaInvalida as erro:
        raise _erro(str(erro), "justificativa_invalida") from erro

    # Dado de saúde: quem registrou e sobre quem fica na auditoria, o motivo não.
    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="falta_justificada_registrada",
        entidade="aluno",
        entidade_id=aluno.id,
        dados={"justificativa_id": justificada.id, "dias_letivos": justificada.dias_letivos},
        ip=endereco_do_pedido(pedido),
    )
    return {
        "justificativa": servico_de_justificadas.como_o_usuario_ve(justificada, usuario),
        "avisos": [{"texto": aviso.texto, "grave": aviso.grave} for aviso in avisos],
    }


@rotas.get(
    "/alunos/{aluno_id}/faltas-justificadas",
    response_model=list[esquemas.JustificativaNaFicha],
)
def listar(
    aluno_id: int, pedido: Request, sessao: SessaoBanco, usuario: UsuarioAprovado
) -> list[dict]:
    """RF21 - o professor recebe o período; o motivo só para quem pode ver."""
    aluno = _aluno_permitido(sessao, usuario, aluno_id)
    justificadas = servico_de_justificadas.listar(sessao, aluno.id)

    if justificadas and servico_de_justificadas.pode_ver_motivo(usuario):
        auditoria.registrar(
            sessao,
            usuario_id=usuario.id,
            acao="motivo_de_falta_justificada_consultado",
            entidade="aluno",
            entidade_id=aluno.id,
            ip=endereco_do_pedido(pedido),
        )
    return [
        servico_de_justificadas.como_o_usuario_ve(justificada, usuario)
        for justificada in justificadas
    ]


@rotas.get("/calendario/{ano}/hoje")
def dia_de_hoje(ano: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> dict:
    """Se hoje é dia letivo — usado pelo painel e pelos avisos."""
    from app.dominio import calendario as regras

    calendario = _calendario(sessao, usuario, ano)
    hoje = hoje_na_escola()
    return {
        "data": hoje,
        "letivo": regras.e_dia_letivo(hoje, servico.faixas(calendario)),
        "tipo": next(
            (
                str(dia.tipo)
                for dia in calendario.dias
                if dia.inicio <= hoje <= dia.fim and dia.tipo != TipoDeDia.SABADO_LETIVO
            ),
            None,
        ),
    }
