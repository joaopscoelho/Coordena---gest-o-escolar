"""Envio de arquivo do aparelho (RF06).

Guarda em disco por enquanto; trocar por armazenamento compatível com S3 é
questão de mudar `_guardar` (escopo, seção 3).
"""

import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.core.config import obter_config
from app.core.dependencias import SessaoBanco, UsuarioAprovado, exigir_csrf
from app.core.tempo import hoje_na_escola
from app.esquemas.conversas import AnexoCriado
from app.modelos.mensagem import Anexo
from app.servicos import conversas as servico_de_conversas

rotas = APIRouter(prefix="/anexos", tags=["anexos"])

arquivo_enviado = File(...)

#: Tipos aceitos: foto do caderno, PDF do atestado, planilha, documento.
TIPOS_ACEITOS = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "application/pdf",
    "text/plain",
    "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

PEDACO = 64 * 1024


def _pasta_do_dia() -> Path:
    hoje = hoje_na_escola()
    pasta = Path(obter_config().pasta_anexos) / f"{hoje:%Y}" / f"{hoje:%m}"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


@rotas.post(
    "",
    response_model=AnexoCriado,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_csrf)],
)
async def enviar(
    sessao: SessaoBanco,
    usuario: UsuarioAprovado,
    arquivo: UploadFile = arquivo_enviado,
) -> Anexo:
    config = obter_config()
    limite = config.anexo_tamanho_maximo_mb * 1024 * 1024

    if arquivo.content_type not in TIPOS_ACEITOS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "codigo": "tipo_nao_aceito",
                "mensagem": "Envie foto, PDF, planilha ou documento.",
            },
        )

    destino = _pasta_do_dia() / f"{secrets.token_hex(16)}"
    tamanho = 0
    with destino.open("wb") as saida:
        while pedaco := await arquivo.read(PEDACO):
            tamanho += len(pedaco)
            if tamanho > limite:
                saida.close()
                destino.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail={
                        "codigo": "arquivo_grande",
                        "mensagem": f"O limite é {config.anexo_tamanho_maximo_mb} MB.",
                    },
                )
            saida.write(pedaco)

    anexo = Anexo(
        escola_id=usuario.escola_id,
        enviado_por_id=usuario.id,
        nome=(arquivo.filename or "arquivo")[:255],
        tamanho=tamanho,
        tipo_mime=arquivo.content_type,
        caminho_storage=str(destino),
    )
    sessao.add(anexo)
    sessao.flush()
    return anexo


@rotas.get("/{anexo_id}")
def baixar(anexo_id: int, sessao: SessaoBanco, usuario: UsuarioAprovado) -> Response:
    """Só quem participa da conversa do anexo consegue baixar."""
    anexo = sessao.get(Anexo, anexo_id)
    if anexo is None or anexo.escola_id != usuario.escola_id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})

    if anexo.mensagem_id is not None:
        mensagem = anexo.mensagem
        if mensagem is None:
            raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})
        try:
            servico_de_conversas.obter_membro(sessao, mensagem.conversa_id, usuario)
        except servico_de_conversas.SemAcessoAConversa as erro:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"codigo": "sem_acesso", "mensagem": "Este arquivo não é da sua conversa."},
            ) from erro
    elif anexo.enviado_por_id != usuario.id:
        raise HTTPException(status_code=404, detail={"codigo": "nao_encontrado"})

    caminho = Path(anexo.caminho_storage)
    if not caminho.exists():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={"codigo": "arquivo_sumiu", "mensagem": "O arquivo não está mais no servidor."},
        )
    return Response(
        content=caminho.read_bytes(),
        media_type=anexo.tipo_mime,
        headers={"Content-Disposition": f'inline; filename="{anexo.nome}"'},
    )
