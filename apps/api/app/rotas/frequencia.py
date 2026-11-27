"""Painel de frequência, ficha do aluno, busca ativa e Conselho Tutelar."""

from datetime import datetime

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
from app.core.tempo import agora_utc, para_fuso_escola
from app.esquemas import frequencia as esquemas
from app.modelos.aluno import Aluno
from app.modelos.escola import Escola
from app.modelos.frequencia import BuscaAtiva, RegistroAluno, TipoAlerta
from app.modelos.usuario import Usuario
from app.servicos import busca_ativa as servico_de_busca
from app.servicos import frequencia as servico
from app.servicos.busca_ativa import BuscaAtivaInvalida

rotas = APIRouter(tags=["frequencia"])

quem_abre_busca = Depends(exigir_perfis(Perfil.DIRECAO, Perfil.ESPECIALISTA))


def _aluno_permitido(sessao, usuario: Usuario, aluno_id: int) -> Aluno:
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None or aluno.escola_id != usuario.escola_id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})
    permitidas = servico.turmas_permitidas(sessao, usuario)
    if permitidas is not None and aluno.turma_id not in permitidas:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"codigo": "turma_fora_do_seu_acesso"},
        )
    return aluno


@rotas.get("/frequencia/resumo", response_model=esquemas.ResumoDaFrequencia)
def resumo(sessao: SessaoBanco, usuario: UsuarioAprovado, turma: int | None = None) -> dict:
    """RF12 e RF13 - indicadores e situação de cada turma."""
    return servico.resumo(sessao, usuario, turma_id=turma)


@rotas.get("/frequencia/alunos", response_model=list[esquemas.AlunoNaFrequencia])
def alunos(
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    turma: int | None = None,
    alerta: TipoAlerta | None = None,
    q: str | None = None,
    com_alerta: bool = False,
) -> list[esquemas.AlunoNaFrequencia]:
    """RF14 - lista com filtros e busca por nome ou matrícula."""
    itens = servico.listar_alunos(
        sessao, usuario, turma_id=turma, alerta=alerta, q=q, somente_com_alerta=com_alerta
    )
    return [
        esquemas.AlunoNaFrequencia(
            aluno=item.aluno,
            retrato=item.retrato,
            alertas=item.alertas,
            busca_ativa=item.busca_ativa,
            faixa=servico.faixa_de(item.percentual),
        )
        for item in itens
    ]


@rotas.get("/alunos/{aluno_id}/frequencia", response_model=esquemas.FichaDoAluno)
def ficha(
    aluno_id: int, pedido: Request, sessao: SessaoBanco, usuario: UsuarioAprovado
) -> esquemas.FichaDoAluno:
    """RF15 - ficha com números, alertas explicados e histórico."""
    aluno = _aluno_permitido(sessao, usuario, aluno_id)
    dados = servico.ficha(sessao, usuario, aluno)

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="ficha_de_frequencia_consultada",
        entidade="aluno",
        entidade_id=aluno.id,
        ip=endereco_do_pedido(pedido),
    )

    return esquemas.FichaDoAluno(
        aluno=aluno,
        turma=aluno.turma,
        retrato=dados["retrato"],
        alertas=[esquemas.AlertaDoAluno(**item) for item in dados["alertas"]],
        evolucao=[esquemas.PontoDaEvolucao(**item) for item in dados["evolucao"]],
        historico=dados["historico"],
        busca_ativa=dados["busca_ativa"],
        limite_conselho_tutelar=dados["limite_conselho_tutelar"],
    )


@rotas.post(
    "/alunos/{aluno_id}/registros",
    response_model=esquemas.RegistroDoAluno,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def registrar(
    aluno_id: int,
    corpo: esquemas.NovoRegistro,
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
) -> RegistroAluno:
    """Observação, contato com a família ou ocorrência no histórico do aluno."""
    aluno = _aluno_permitido(sessao, usuario, aluno_id)
    mensagem_id = None
    if corpo.publicar_no_grupo:
        mensagem_id = servico_de_busca.publicar_no_grupo(
            sessao, aluno, usuario, f"{aluno.nome}: {corpo.texto.strip()}"
        )
    registro = RegistroAluno(
        aluno_id=aluno.id,
        tipo=corpo.tipo,
        texto=corpo.texto.strip(),
        autor_id=usuario.id,
        mensagem_id=mensagem_id,
    )
    sessao.add(registro)
    sessao.flush()
    return registro


# ------------------------------------------------------------------ busca ativa
@rotas.get("/buscas-ativas", response_model=list[esquemas.BuscaAtivaResumo])
def listar_buscas(
    sessao: SessaoBanco, usuario: UsuarioAprovado, abertas: bool = True
) -> list[BuscaAtiva]:
    buscas = servico_de_busca.listar(sessao, usuario.escola_id, abertas=abertas)
    permitidas = servico.turmas_permitidas(sessao, usuario)
    if permitidas is None:
        return buscas
    return [busca for busca in buscas if busca.aluno.turma_id in permitidas]


@rotas.post(
    "/buscas-ativas",
    response_model=esquemas.BuscaAtivaResumo,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def abrir_busca(
    corpo: esquemas.AbrirBuscaAtiva,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_abre_busca,
) -> BuscaAtiva:
    """RF16 - abre a busca ativa e avisa o grupo da turma."""
    aluno = _aluno_permitido(sessao, usuario, corpo.aluno_id)
    try:
        busca = servico_de_busca.abrir(sessao, aluno, usuario, motivo=corpo.motivo)
    except BuscaAtivaInvalida as erro:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"codigo": "ja_existe", "mensagem": str(erro)},
        ) from erro

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="busca_ativa_aberta",
        entidade="aluno",
        entidade_id=aluno.id,
        dados={"busca_ativa_id": busca.id},
        ip=endereco_do_pedido(pedido),
    )
    return busca


def _busca_permitida(sessao, usuario: Usuario, busca_id: int) -> BuscaAtiva:
    busca = sessao.get(BuscaAtiva, busca_id)
    if busca is None:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrada"})
    _aluno_permitido(sessao, usuario, busca.aluno_id)
    return busca


@rotas.post(
    "/buscas-ativas/{busca_id}/registros",
    response_model=esquemas.RegistroDoAluno,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
def registrar_contato(
    busca_id: int,
    corpo: esquemas.RegistrarContato,
    sessao: SessaoBanco,
    usuario: Usuario = quem_abre_busca,
) -> RegistroAluno:
    busca = _busca_permitida(sessao, usuario, busca_id)
    try:
        return servico_de_busca.registrar_contato(sessao, busca, usuario, texto=corpo.texto)
    except BuscaAtivaInvalida as erro:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"codigo": "busca_invalida", "mensagem": str(erro)},
        ) from erro


@rotas.patch(
    "/buscas-ativas/{busca_id}",
    response_model=esquemas.BuscaAtivaResumo,
    dependencies=[Depends(exigir_csrf)],
)
def encerrar_busca(
    busca_id: int,
    corpo: esquemas.EncerrarBuscaAtiva,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_abre_busca,
) -> BuscaAtiva:
    busca = _busca_permitida(sessao, usuario, busca_id)
    try:
        encerrada = servico_de_busca.encerrar(
            sessao, busca, usuario, resultado=corpo.resultado, observacao=corpo.observacao
        )
    except BuscaAtivaInvalida as erro:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"codigo": "busca_invalida", "mensagem": str(erro)},
        ) from erro

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="busca_ativa_encerrada",
        entidade="aluno",
        entidade_id=busca.aluno_id,
        dados={"resultado": str(corpo.resultado)},
        ip=endereco_do_pedido(pedido),
    )
    return encerrada


# ------------------------------------------------------------------ conselho tutelar
def _texto_da_relacao(escola: str, linhas: list[dict], quando: datetime) -> str:
    """RF17 - texto pronto para colar no ofício ou no e-mail."""
    cabecalho = [
        f"Relação de alunos com faltas acima do limite legal — {escola}",
        f"Gerada em {para_fuso_escola(quando):%d/%m/%Y às %H:%M}",
        "Base: LDB, art. 12, VIII (faltas acima de 7,5% dos dias letivos).",
        "",
    ]
    corpo = []
    for posicao, linha in enumerate(linhas, start=1):
        presenca = (
            f"{linha['percentual_presenca'] * 100:.1f}%".replace(".", ",")
            if linha["percentual_presenca"] is not None
            else "—"
        )
        justificadas = linha["faltas_justificadas"]
        complemento = (
            f", das quais {justificadas} justificadas" if justificadas else ", nenhuma justificada"
        )
        identificacao = (
            f"{posicao}. {linha['nome']} (matrícula {linha['matricula']}) "
            f"— turma {linha['turma']}: "
        )
        corpo.append(
            identificacao
            + f"{linha['faltas']} faltas em {linha['dias_letivos']} dias letivos{complemento}. "
            + f"Frequência: {presenca}."
        )
    if not corpo:
        corpo.append("Nenhum aluno acima do limite neste momento.")
    return "\n".join(cabecalho + corpo)


@rotas.get("/conselho-tutelar/relacao", response_model=esquemas.RelacaoDoConselhoTutelar)
def relacao_do_conselho(
    pedido: Request, sessao: SessaoBanco, usuario: UsuarioAprovado
) -> esquemas.RelacaoDoConselhoTutelar:
    if usuario.perfil not in (Perfil.DIRECAO, Perfil.ESPECIALISTA):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "codigo": "sem_permissao",
                "mensagem": "Só a direção e a especialista geram esta relação.",
            },
        )

    linhas = servico.relacao_do_conselho_tutelar(sessao, usuario)
    escola = sessao.get(Escola, usuario.escola_id)
    agora = agora_utc()

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="relacao_conselho_tutelar_gerada",
        entidade="escola",
        entidade_id=usuario.escola_id,
        dados={"alunos": len(linhas)},
        ip=endereco_do_pedido(pedido),
    )

    return esquemas.RelacaoDoConselhoTutelar(
        geradaem=agora,
        escola=escola.nome if escola else "",
        total=len(linhas),
        linhas=[esquemas.LinhaDoConselhoTutelar(**linha) for linha in linhas],
        texto=_texto_da_relacao(escola.nome if escola else "", linhas, agora),
    )
