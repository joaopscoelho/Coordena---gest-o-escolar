"""Importação das planilhas de frequência (RF30 a RF34).

O caminho é sempre o mesmo: ler o arquivo, validar linha a linha, mostrar a
prévia com o que vai mudar e só então aplicar. O arquivo original não é
guardado (RF34); fica o retrato dos números e a assinatura do cabeçalho.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tempo import agora_utc
from app.dominio import frequencia as regras
from app.modelos.aluno import Aluno
from app.modelos.escola import Escola
from app.modelos.frequencia import (
    Alerta,
    FrequenciaSnapshot,
    Importacao,
    MapeamentoColunas,
    SituacaoImportacao,
    TipoImportacao,
)
from app.modelos.turma import Turma
from app.servicos import alertas as servico_de_alertas
from app.servicos import mapeamento as servico_de_mapeamento
from app.servicos import planilha as leitor
from app.servicos.turma_codigo import tentar_ler_codigo_de_turma


class ImportacaoInvalida(Exception):
    pass


@dataclass(slots=True)
class LinhaLida:
    numero: int
    aba: str
    matricula: str
    nome: str
    turma_codigo: str | None = None
    dias_letivos: int | None = None
    faltas: int | None = None
    faltas_justificadas: int | None = None
    dias_mes: int | None = None
    faltas_mes: int | None = None
    faltas_seguidas: int | None = None
    media: float | None = None
    percentual_presenca: float | None = None
    pe_de_meia: bool | None = None


@dataclass(slots=True)
class ErroDeLinha:
    numero: int
    aba: str
    coluna: str | None
    mensagem: str

    def como_dicionario(self) -> dict[str, Any]:
        return {
            "numero": self.numero,
            "aba": self.aba,
            "coluna": self.coluna,
            "mensagem": self.mensagem,
        }


@dataclass(slots=True)
class Previa:
    importacao: Importacao
    linhas: list[LinhaLida]
    erros: list[ErroDeLinha]
    alunos_novos: list[str] = field(default_factory=list)
    alunos_conhecidos: int = 0
    turmas_novas: list[str] = field(default_factory=list)
    alertas_que_surgem: list[dict[str, Any]] = field(default_factory=list)
    alertas_que_somem: list[dict[str, Any]] = field(default_factory=list)
    faixas: dict[str, int] = field(default_factory=dict)
    dias_letivos_estimados: int | None = None
    aviso_de_dias_letivos: str | None = None


# ------------------------------------------------------------------ conversão
def _texto(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def _inteiro(valor: Any) -> int | None:
    texto = _texto(valor).replace(".", "").replace(",", ".")
    if not texto:
        return None
    try:
        return int(round(float(texto)))
    except ValueError:
        raise ValueError(f"{valor!r} não é um número inteiro") from None


def _decimal(valor: Any) -> float | None:
    texto = _texto(valor).replace("%", "").strip().replace(",", ".")
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        raise ValueError(f"{valor!r} não é um número") from None


def _fracao_de_presenca(valor: Any) -> float | None:
    """A planilha "BA" traz 0 a 1; outras trazem 0 a 100. Aceita as duas."""
    numero = _decimal(valor)
    if numero is None:
        return None
    if numero < 0:
        raise ValueError("presença negativa")
    return numero / 100 if numero > 1 else numero


def _booleano(valor: Any) -> bool | None:
    texto = leitor.normalizar(valor)
    if not texto:
        return None
    if texto in {"sim", "s", "true", "1", "x", "participa"}:
        return True
    if texto in {"nao", "n", "false", "0", "nao participa"}:
        return False
    return None


# ------------------------------------------------------------------ leitura
def ler_linhas(
    abas: list[leitor.Aba], mapa: dict[str, str]
) -> tuple[list[LinhaLida], list[ErroDeLinha]]:
    """Converte as células em números, anotando o que não deu para converter."""
    linhas: list[LinhaLida] = []
    erros: list[ErroDeLinha] = []

    conversores = {
        "dias_letivos": _inteiro,
        "faltas": _inteiro,
        "faltas_justificadas": _inteiro,
        "dias_mes": _inteiro,
        "faltas_mes": _inteiro,
        "faltas_seguidas": _inteiro,
        "media": _decimal,
        "percentual_presenca": _fracao_de_presenca,
        "pe_de_meia": _booleano,
    }

    for aba in abas:
        for posicao, bruta in enumerate(aba.linhas, start=aba.linha_do_cabecalho + 1):
            matricula = _texto(bruta.get(mapa.get("matricula", ""), ""))
            nome = _texto(bruta.get(mapa.get("nome", ""), ""))
            if not matricula and not nome:
                continue
            if not matricula:
                erros.append(
                    ErroDeLinha(posicao, aba.nome, mapa.get("matricula"), "Linha sem matrícula.")
                )
                continue
            if not nome:
                erros.append(ErroDeLinha(posicao, aba.nome, mapa.get("nome"), "Linha sem nome."))
                continue

            linha = LinhaLida(
                numero=posicao,
                aba=aba.nome,
                matricula=matricula,
                nome=nome,
                turma_codigo=_texto(bruta.get(mapa.get("turma", ""), "")) or None,
            )

            houve_erro = False
            for chave, conversor in conversores.items():
                coluna = mapa.get(chave)
                if not coluna:
                    continue
                try:
                    setattr(linha, chave, conversor(bruta.get(coluna)))
                except ValueError as erro:
                    erros.append(ErroDeLinha(posicao, aba.nome, coluna, str(erro)))
                    houve_erro = True

            if houve_erro:
                continue

            if linha.faltas is not None and linha.faltas < 0:
                erros.append(
                    ErroDeLinha(posicao, aba.nome, mapa.get("faltas"), "Faltas negativas.")
                )
                continue
            if (
                linha.dias_letivos is not None
                and linha.faltas is not None
                and linha.faltas > linha.dias_letivos
            ):
                erros.append(
                    ErroDeLinha(
                        posicao,
                        aba.nome,
                        mapa.get("faltas"),
                        f"{linha.faltas} faltas em {linha.dias_letivos} dias letivos.",
                    )
                )
                continue

            linhas.append(linha)

    return linhas, erros


def _dias_letivos_da_linha(linha: LinhaLida, estimativa: int | None) -> int | None:
    if linha.dias_letivos is not None:
        return linha.dias_letivos
    if linha.percentual_presenca is not None and linha.faltas:
        return regras.estimar_dias_letivos(linha.faltas, linha.percentual_presenca)
    return estimativa


def estimar_dias_do_periodo(linhas: list[LinhaLida]) -> int | None:
    """RF32 - sem coluna de dias letivos, deduz pelo conjunto das linhas.

    Usa a mediana das estimativas de cada aluno: uma linha estranha não
    desloca o período inteiro.
    """
    estimativas = [
        valor
        for linha in linhas
        if linha.percentual_presenca is not None
        and linha.faltas
        and (valor := regras.estimar_dias_letivos(linha.faltas, linha.percentual_presenca))
    ]
    if not estimativas:
        return None
    estimativas.sort()
    return estimativas[len(estimativas) // 2]


# ------------------------------------------------------------------ prévia
def _faixa(percentual: float | None) -> str:
    if percentual is None:
        return "sem_dados"
    if percentual < 0.50:
        return "abaixo_de_50"
    if percentual < 0.75:
        return "entre_50_e_75"
    if percentual < 0.90:
        return "entre_75_e_90"
    return "acima_de_90"


def preparar_previa(
    sessao: Session,
    escola: Escola,
    *,
    tipo: TipoImportacao,
    arquivo_nome: str,
    conteudo: bytes,
    mapa: dict[str, str] | None = None,
    usuario_id: int | None = None,
    periodo_inicio: date | None = None,
    periodo_fim: date | None = None,
) -> tuple[Previa, dict[str, str], list[leitor.Aba]]:
    """Lê o arquivo e monta o que vai acontecer, sem gravar nada de frequência."""
    abas = leitor.ler(conteudo, arquivo_nome)
    assinatura = abas[0].assinatura

    if mapa is None:
        lembrado = sessao.scalar(
            select(MapeamentoColunas).where(
                MapeamentoColunas.escola_id == escola.id,
                MapeamentoColunas.assinatura_cabecalho == assinatura,
                MapeamentoColunas.tipo == tipo,
            )
        )
        mapa = dict(lembrado.mapa_json) if lembrado else servico_de_mapeamento.adivinhar(abas[0])

    faltando = servico_de_mapeamento.faltando(mapa, tipo)
    if faltando:
        nomes = ", ".join(campo.rotulo for campo in faltando)
        raise ImportacaoInvalida(f"Faltou dizer qual coluna tem: {nomes}.")

    linhas, erros = ler_linhas(abas, mapa)
    estimativa = estimar_dias_do_periodo(linhas)

    importacao = Importacao(
        escola_id=escola.id,
        tipo=tipo,
        situacao=SituacaoImportacao.PREVIA,
        arquivo_nome=arquivo_nome[:255],
        assinatura_cabecalho=assinatura[:255],
        periodo_inicio=periodo_inicio,
        periodo_fim=periodo_fim,
        dias_letivos_periodo=estimativa,
        linhas=len(linhas),
        linhas_com_erro=len(erros),
        erros_json=[erro.como_dicionario() for erro in erros[:200]],
        criado_por_id=usuario_id,
    )
    sessao.add(importacao)
    sessao.flush()

    previa = Previa(
        importacao=importacao,
        linhas=linhas,
        erros=erros,
        dias_letivos_estimados=estimativa,
    )

    if tipo == TipoImportacao.BUSCA_ATIVA and not mapa.get("dias_letivos"):
        previa.aviso_de_dias_letivos = "A planilha não traz dias letivos. " + (
            f"Calculei cerca de {estimativa} dias letivos no período a partir das faltas "
            "e do percentual de presença."
            if estimativa
            else "Não deu para calcular o período a partir das faltas."
        )

    conhecidos = {
        aluno.matricula: aluno
        for aluno in sessao.scalars(select(Aluno).where(Aluno.escola_id == escola.id))
    }
    codigos_de_turma = {
        turma.codigo_externo
        for turma in sessao.scalars(select(Turma).where(Turma.escola_id == escola.id))
    }

    faixas: dict[str, int] = {}
    for linha in linhas:
        aluno = conhecidos.get(linha.matricula)
        if aluno is None:
            previa.alunos_novos.append(f"{linha.nome} ({linha.matricula})")
        else:
            previa.alunos_conhecidos += 1

        if linha.turma_codigo:
            lida = tentar_ler_codigo_de_turma(linha.turma_codigo)
            codigo = lida.codigo_externo if lida else None
            if codigo and codigo not in codigos_de_turma:
                rotulo = lida.nome_exibicao if lida else linha.turma_codigo
                if rotulo not in previa.turmas_novas:
                    previa.turmas_novas.append(rotulo)

        dias = _dias_letivos_da_linha(linha, estimativa)
        percentual = (
            linha.percentual_presenca
            if linha.percentual_presenca is not None
            else (regras.percentual_presenca(dias, linha.faltas or 0) if dias else None)
        )
        faixas[_faixa(percentual)] = faixas.get(_faixa(percentual), 0) + 1

        if aluno is not None:
            pedidos = servico_de_alertas.avaliar(
                escola,
                dias_letivos=dias,
                faltas=linha.faltas,
                faltas_seguidas=linha.faltas_seguidas,
                faltas_justificadas=linha.faltas_justificadas,
                dias_mes=linha.dias_mes,
                faltas_mes=linha.faltas_mes,
                media=linha.media,
                participa_pe_de_meia=(
                    linha.pe_de_meia if linha.pe_de_meia is not None else aluno.participa_pe_de_meia
                ),
            )
            abertos = {
                alerta.tipo for alerta in servico_de_alertas.abertos_do_aluno(sessao, aluno.id)
            }
            for tipo_de_alerta in pedidos:
                if tipo_de_alerta not in abertos:
                    previa.alertas_que_surgem.append(
                        {"aluno": linha.nome, "tipo": str(tipo_de_alerta)}
                    )
            # Na lista de busca ativa só entram alunos em alerta; ela não pode
            # fechar alertas de quem nem aparece no arquivo.
            if tipo == TipoImportacao.COMPLETO:
                for tipo_de_alerta in abertos - set(pedidos):
                    previa.alertas_que_somem.append(
                        {"aluno": linha.nome, "tipo": str(tipo_de_alerta)}
                    )

    previa.faixas = faixas
    importacao.resumo_json = {
        "alunos_novos": len(previa.alunos_novos),
        "alunos_conhecidos": previa.alunos_conhecidos,
        "turmas_novas": previa.turmas_novas,
        "alertas_que_surgem": len(previa.alertas_que_surgem),
        "alertas_que_somem": len(previa.alertas_que_somem),
        "faixas": faixas,
    }
    sessao.add(importacao)
    return previa, mapa, abas


# ------------------------------------------------------------------ aplicar
def aplicar(
    sessao: Session,
    escola: Escola,
    importacao: Importacao,
    linhas: list[LinhaLida],
    mapa: dict[str, str],
) -> dict[str, Any]:
    """Grava os retratos, acerta os alertas e guarda o mapeamento para a próxima."""
    if importacao.situacao != SituacaoImportacao.PREVIA:
        raise ImportacaoInvalida("Esta importação já foi aplicada ou desfeita.")

    conhecidos = {
        aluno.matricula: aluno
        for aluno in sessao.scalars(select(Aluno).where(Aluno.escola_id == escola.id))
    }
    turmas = {
        turma.codigo_externo: turma
        for turma in sessao.scalars(select(Turma).where(Turma.escola_id == escola.id))
    }

    criados, atualizados = 0, 0
    abertos, fechados = 0, 0

    for linha in linhas:
        turma = None
        if linha.turma_codigo:
            lida = tentar_ler_codigo_de_turma(linha.turma_codigo)
            if lida:
                turma = turmas.get(lida.codigo_externo)
                if turma is None:
                    turma = Turma(
                        escola_id=escola.id,
                        codigo_externo=lida.codigo_externo,
                        serie=lida.serie,
                        etapa=lida.etapa,
                        numero=lida.numero,
                        nome_exibicao=lida.nome_exibicao,
                        ano_letivo=agora_utc().year,
                    )
                    sessao.add(turma)
                    sessao.flush()
                    turmas[lida.codigo_externo] = turma

        aluno = conhecidos.get(linha.matricula)
        if aluno is None:
            aluno = Aluno(
                escola_id=escola.id,
                matricula=linha.matricula,
                nome=linha.nome,
                turma_id=turma.id if turma else None,
                participa_pe_de_meia=bool(linha.pe_de_meia),
            )
            sessao.add(aluno)
            sessao.flush()
            conhecidos[linha.matricula] = aluno
            criados += 1
        else:
            aluno.nome = linha.nome
            if turma is not None:
                aluno.turma_id = turma.id
            if linha.pe_de_meia is not None:
                aluno.participa_pe_de_meia = linha.pe_de_meia
            sessao.add(aluno)
            atualizados += 1

        dias = _dias_letivos_da_linha(linha, importacao.dias_letivos_periodo)
        percentual = (
            linha.percentual_presenca
            if linha.percentual_presenca is not None
            else (regras.percentual_presenca(dias, linha.faltas or 0) if dias else None)
        )

        sessao.add(
            FrequenciaSnapshot(
                importacao_id=importacao.id,
                aluno_id=aluno.id,
                dias_letivos=dias,
                faltas=linha.faltas,
                faltas_justificadas_importadas=linha.faltas_justificadas,
                dias_mes=linha.dias_mes,
                faltas_mes=linha.faltas_mes,
                faltas_seguidas=linha.faltas_seguidas,
                media=linha.media,
                percentual_presenca=percentual,
            )
        )

        pedidos = servico_de_alertas.avaliar(
            escola,
            dias_letivos=dias,
            faltas=linha.faltas,
            faltas_seguidas=linha.faltas_seguidas,
            faltas_justificadas=linha.faltas_justificadas,
            dias_mes=linha.dias_mes,
            faltas_mes=linha.faltas_mes,
            media=linha.media,
            participa_pe_de_meia=aluno.participa_pe_de_meia,
        )
        if importacao.tipo == TipoImportacao.BUSCA_ATIVA:
            # A lista "BA" só enxerga um recorte da turma: ela abre alertas, mas
            # nunca fecha os que já estavam abertos por outro motivo (RF30).
            for ja_aberto in servico_de_alertas.abertos_do_aluno(sessao, aluno.id):
                pedidos.setdefault(ja_aberto.tipo, ja_aberto.severidade)

        mudanca = servico_de_alertas.aplicar(sessao, aluno, pedidos, importacao_id=importacao.id)
        abertos += len(mudanca.abertos)
        fechados += len(mudanca.fechados)

    importacao.situacao = SituacaoImportacao.APLICADA
    importacao.aplicada_em = agora_utc()
    importacao.resumo_json = {
        **(importacao.resumo_json or {}),
        "alunos_criados": criados,
        "alunos_atualizados": atualizados,
        "alertas_abertos": abertos,
        "alertas_fechados": fechados,
    }
    sessao.add(importacao)

    _lembrar_mapeamento(sessao, escola, importacao, mapa)
    return importacao.resumo_json


def _lembrar_mapeamento(
    sessao: Session, escola: Escola, importacao: Importacao, mapa: dict[str, str]
) -> None:
    """RF29 - na próxima importação do mesmo formato, já vem pronto."""
    guardado = sessao.scalar(
        select(MapeamentoColunas).where(
            MapeamentoColunas.escola_id == escola.id,
            MapeamentoColunas.assinatura_cabecalho == importacao.assinatura_cabecalho,
            MapeamentoColunas.tipo == importacao.tipo,
        )
    )
    if guardado is None:
        guardado = MapeamentoColunas(
            escola_id=escola.id,
            assinatura_cabecalho=importacao.assinatura_cabecalho or "",
            tipo=importacao.tipo,
            mapa_json=mapa,
        )
    else:
        guardado.mapa_json = mapa
    guardado.usado_em = agora_utc()
    # O objeto recém-criado ainda não passou pelo flush, então o padrão da coluna
    # não foi aplicado: começa do zero na mão.
    guardado.vezes_usado = (guardado.vezes_usado or 0) + 1
    sessao.add(guardado)


# ------------------------------------------------------------------ desfazer
def desfazer(sessao: Session, escola: Escola, importacao: Importacao) -> dict[str, int]:
    """RF33 - volta os alertas e apaga os retratos daquela importação."""
    if importacao.situacao != SituacaoImportacao.APLICADA:
        raise ImportacaoInvalida("Só dá para desfazer uma importação que foi aplicada.")

    ultima = sessao.scalar(
        select(Importacao)
        .where(
            Importacao.escola_id == escola.id,
            Importacao.situacao == SituacaoImportacao.APLICADA,
        )
        .order_by(Importacao.aplicada_em.desc())
        .limit(1)
    )
    if ultima is not None and ultima.id != importacao.id:
        raise ImportacaoInvalida(
            "Só a última importação aplicada pode ser desfeita. "
            f"A última foi a de {ultima.arquivo_nome}."
        )

    abertos_por_ela = list(
        sessao.scalars(select(Alerta).where(Alerta.importacao_id == importacao.id))
    )
    for alerta in abertos_por_ela:
        sessao.delete(alerta)

    retratos = list(
        sessao.scalars(
            select(FrequenciaSnapshot).where(FrequenciaSnapshot.importacao_id == importacao.id)
        )
    )
    for retrato in retratos:
        sessao.delete(retrato)

    importacao.situacao = SituacaoImportacao.DESFEITA
    importacao.desfeita_em = agora_utc()
    sessao.add(importacao)
    return {"alertas_removidos": len(abertos_por_ela), "retratos_removidos": len(retratos)}
