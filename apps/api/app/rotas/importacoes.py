"""Importação de planilhas de frequência (RF28 a RF34).

A prévia e a aplicação recebem o mesmo arquivo: o servidor nunca guarda a
planilha (RF34), então o app reenvia o arquivo que já está no navegador ao
confirmar. Assim não há estado pendurado entre os dois passos.
"""

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select

from app.core import auditoria
from app.core.config import obter_config
from app.core.dependencias import SessaoBanco, endereco_do_pedido, exigir_csrf, exigir_perfis
from app.core.perfis import Perfil
from app.esquemas import frequencia as esquemas
from app.modelos.escola import Escola
from app.modelos.frequencia import Importacao, MapeamentoColunas, TipoImportacao
from app.modelos.usuario import Usuario
from app.servicos import importacao as servico
from app.servicos import mapeamento as servico_de_mapeamento
from app.servicos.importacao import ImportacaoInvalida
from app.servicos.planilha import PlanilhaInvalida

rotas = APIRouter(prefix="/importacoes", tags=["importacoes"])

quem_importa = Depends(exigir_perfis(Perfil.DIRECAO, Perfil.SECRETARIA))
arquivo_enviado = File(...)
tipo_enviado = Form(TipoImportacao.COMPLETO)
mapa_enviado = Form(None)


def _erro(mensagem: str, codigo: str, http: int = status.HTTP_422_UNPROCESSABLE_CONTENT):
    return HTTPException(status_code=http, detail={"codigo": codigo, "mensagem": mensagem})


async def _ler_arquivo(arquivo: UploadFile) -> bytes:
    limite = obter_config().anexo_tamanho_maximo_mb * 1024 * 1024
    conteudo = await arquivo.read(limite + 1)
    if len(conteudo) > limite:
        raise _erro(
            f"A planilha passa de {obter_config().anexo_tamanho_maximo_mb} MB.",
            "arquivo_grande",
            status.HTTP_413_CONTENT_TOO_LARGE,
        )
    return conteudo


def _mapa_do_formulario(mapa: str | None) -> dict[str, str] | None:
    if not mapa:
        return None
    try:
        lido = json.loads(mapa)
    except json.JSONDecodeError as erro:
        raise _erro("Mapeamento de colunas inválido.", "mapa_invalido") from erro
    if not isinstance(lido, dict):
        raise _erro("Mapeamento de colunas inválido.", "mapa_invalido")
    return {str(chave): str(valor) for chave, valor in lido.items() if valor}


def _escola(sessao, usuario: Usuario) -> Escola:
    escola = sessao.get(Escola, usuario.escola_id)
    if escola is None:
        raise _erro("Escola não encontrada.", "sem_escola", status.HTTP_404_NOT_FOUND)
    return escola


@rotas.post(
    "",
    response_model=esquemas.PreviaDaImportacao,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
async def previa(
    sessao: SessaoBanco,
    arquivo: UploadFile = arquivo_enviado,
    tipo: TipoImportacao = tipo_enviado,
    mapa: str | None = mapa_enviado,
    usuario: Usuario = quem_importa,
) -> esquemas.PreviaDaImportacao:
    """RF31 - mostra erros, o que muda e os alertas que surgem, antes de aplicar."""
    conteudo = await _ler_arquivo(arquivo)
    escola = _escola(sessao, usuario)

    try:
        resultado, mapa_usado, abas = servico.preparar_previa(
            sessao,
            escola,
            tipo=tipo,
            arquivo_nome=arquivo.filename or "planilha",
            conteudo=conteudo,
            mapa=_mapa_do_formulario(mapa),
            usuario_id=usuario.id,
        )
    except PlanilhaInvalida as erro:
        raise _erro(str(erro), "planilha_invalida") from erro
    except ImportacaoInvalida as erro:
        raise _erro(str(erro), "mapeamento_incompleto") from erro

    return esquemas.PreviaDaImportacao(
        importacao_id=resultado.importacao.id,
        tipo=tipo,
        arquivo_nome=resultado.importacao.arquivo_nome,
        abas=[aba.nome for aba in abas],
        cabecalho=abas[0].cabecalho,
        mapa=mapa_usado,
        campos=[
            esquemas.ColunaDaPlanilha(**campo) for campo in servico_de_mapeamento.descrever_campos()
        ],
        linhas_validas=len(resultado.linhas),
        erros=[esquemas.ErroDeLinha(**erro.como_dicionario()) for erro in resultado.erros[:100]],
        alunos_novos=resultado.alunos_novos[:50],
        alunos_conhecidos=resultado.alunos_conhecidos,
        turmas_novas=resultado.turmas_novas,
        alertas_que_surgem=[
            esquemas.AlertaQueMuda(**item) for item in resultado.alertas_que_surgem[:50]
        ],
        alertas_que_somem=[
            esquemas.AlertaQueMuda(**item) for item in resultado.alertas_que_somem[:50]
        ],
        faixas=resultado.faixas,
        dias_letivos_estimados=resultado.dias_letivos_estimados,
        aviso_de_dias_letivos=resultado.aviso_de_dias_letivos,
        exemplo=[
            {
                "matricula": linha.matricula,
                "nome": linha.nome,
                "turma": linha.turma_codigo,
                "faltas": linha.faltas,
                "dias_letivos": linha.dias_letivos,
                "percentual_presenca": linha.percentual_presenca,
            }
            for linha in resultado.linhas[:5]
        ],
    )


@rotas.post("/{importacao_id}/aplicar", dependencies=[Depends(exigir_csrf)])
async def aplicar(
    importacao_id: int,
    pedido: Request,
    sessao: SessaoBanco,
    arquivo: UploadFile = arquivo_enviado,
    mapa: str | None = mapa_enviado,
    usuario: Usuario = quem_importa,
) -> dict:
    """Aplica a importação. O mesmo arquivo da prévia deve ser reenviado."""
    importacao = sessao.get(Importacao, importacao_id)
    if importacao is None or importacao.escola_id != usuario.escola_id:
        raise _erro("Importação não encontrada.", "nao_encontrada", status.HTTP_404_NOT_FOUND)

    conteudo = await _ler_arquivo(arquivo)
    escola = _escola(sessao, usuario)

    try:
        from app.servicos import planilha as leitor

        abas = leitor.ler(conteudo, arquivo.filename or importacao.arquivo_nome)
        if abas[0].assinatura != importacao.assinatura_cabecalho:
            raise _erro(
                "O arquivo enviado agora é diferente do que foi conferido na prévia.",
                "arquivo_diferente",
            )

        mapa_usado = _mapa_do_formulario(mapa) or servico_de_mapeamento.adivinhar(abas[0])
        faltando = servico_de_mapeamento.faltando(mapa_usado, importacao.tipo)
        if faltando:
            nomes = ", ".join(campo.rotulo for campo in faltando)
            raise _erro(f"Faltou dizer qual coluna tem: {nomes}.", "mapeamento_incompleto")

        linhas, _ = servico.ler_linhas(abas, mapa_usado)
        resumo = servico.aplicar(sessao, escola, importacao, linhas, mapa_usado)
    except PlanilhaInvalida as erro:
        raise _erro(str(erro), "planilha_invalida") from erro
    except ImportacaoInvalida as erro:
        raise _erro(str(erro), "importacao_invalida") from erro

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="importacao_aplicada",
        entidade="importacao",
        entidade_id=importacao.id,
        dados={"tipo": str(importacao.tipo), **resumo},
        ip=endereco_do_pedido(pedido),
    )
    return {"importacao_id": importacao.id, "resumo": resumo}


@rotas.post("/{importacao_id}/desfazer", dependencies=[Depends(exigir_csrf)])
def desfazer(
    importacao_id: int,
    pedido: Request,
    sessao: SessaoBanco,
    usuario: Usuario = quem_importa,
) -> dict:
    """RF33 - desfaz a última importação aplicada."""
    importacao = sessao.get(Importacao, importacao_id)
    if importacao is None or importacao.escola_id != usuario.escola_id:
        raise _erro("Importação não encontrada.", "nao_encontrada", status.HTTP_404_NOT_FOUND)

    try:
        resultado = servico.desfazer(sessao, _escola(sessao, usuario), importacao)
    except ImportacaoInvalida as erro:
        raise _erro(str(erro), "nao_pode_desfazer") from erro

    auditoria.registrar(
        sessao,
        usuario_id=usuario.id,
        acao="importacao_desfeita",
        entidade="importacao",
        entidade_id=importacao.id,
        dados=resultado,
        ip=endereco_do_pedido(pedido),
    )
    return {"importacao_id": importacao.id, **resultado}


@rotas.get("", response_model=list[esquemas.ImportacaoNaLista])
def historico(sessao: SessaoBanco, usuario: Usuario = quem_importa) -> list[Importacao]:
    """RF33 - quem importou, quando, qual arquivo e o que deu."""
    return list(
        sessao.scalars(
            select(Importacao)
            .where(Importacao.escola_id == usuario.escola_id)
            .order_by(Importacao.criado_em.desc())
            .limit(50)
        )
    )


@rotas.get("/mapeamentos")
def mapeamentos(sessao: SessaoBanco, usuario: Usuario = quem_importa) -> list[dict]:
    guardados = sessao.scalars(
        select(MapeamentoColunas)
        .where(MapeamentoColunas.escola_id == usuario.escola_id)
        .order_by(MapeamentoColunas.usado_em.desc())
    )
    return [
        {
            "id": item.id,
            "tipo": str(item.tipo),
            "colunas": list(item.mapa_json.values()),
            "mapa": item.mapa_json,
            "vezes_usado": item.vezes_usado,
            "usado_em": item.usado_em,
        }
        for item in guardados
    ]
