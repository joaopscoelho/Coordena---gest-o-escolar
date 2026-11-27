"""Leitura de planilhas (RF28).

Aceita `.xlsx`, `.xlsm`, `.xls` e `.csv`, com várias abas e com linhas de título
antes do cabeçalho. O arquivo nunca é gravado: é lido da memória e descartado
(RF34).
"""

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field

MAXIMO_DE_LINHAS_DE_TITULO = 12
EXTENSOES = {".xlsx", ".xlsm", ".xltx", ".xls", ".csv", ".txt"}


class PlanilhaInvalida(Exception):
    pass


@dataclass(slots=True)
class Aba:
    nome: str
    cabecalho: list[str]
    linhas: list[dict[str, object]]
    #: Linhas acima do cabeçalho, como "Relatório de frequência - 3º bimestre".
    titulos: list[str] = field(default_factory=list)
    linha_do_cabecalho: int = 1

    @property
    def assinatura(self) -> str:
        """Identifica o formato do arquivo, para lembrar o mapeamento (RF29)."""
        return "|".join(normalizar(coluna) for coluna in self.cabecalho if coluna)


def normalizar(texto: object) -> str:
    """Minúsculas, sem acento e sem pontuação: 'Nº Faltas' e 'n faltas' batem."""
    if texto is None:
        return ""
    # O indicador ordinal viraria "o" na decomposição ("Nº" -> "no"), o que
    # atrapalha o reconhecimento: some com ele antes.
    bruto = str(texto).replace("º", "").replace("ª", "").replace("°", "")
    sem_acento = unicodedata.normalize("NFKD", bruto)
    sem_acento = "".join(letra for letra in sem_acento if not unicodedata.combining(letra))
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


def _linha_parece_cabecalho(valores: list[object]) -> bool:
    """Cabeçalho é a primeira linha com várias células de texto curto e sem repetição."""
    textos = [str(valor).strip() for valor in valores if valor not in (None, "")]
    if len(textos) < 2:
        return False
    curtos = [texto for texto in textos if len(texto) <= 60]
    if len(curtos) < len(textos):
        return False
    numeros = sum(1 for texto in textos if re.fullmatch(r"-?[\d.,]+", texto))
    if numeros > len(textos) / 2:
        return False
    normalizados = [normalizar(texto) for texto in textos]
    return len(set(normalizados)) == len(normalizados)


def _montar_aba(nome: str, matriz: list[list[object]]) -> Aba | None:
    titulos: list[str] = []
    for posicao, valores in enumerate(matriz[:MAXIMO_DE_LINHAS_DE_TITULO]):
        if _linha_parece_cabecalho(valores):
            cabecalho = [str(valor).strip() if valor is not None else "" for valor in valores]
            while cabecalho and not cabecalho[-1]:
                cabecalho.pop()
            if not cabecalho:
                continue
            linhas = []
            for bruta in matriz[posicao + 1 :]:
                if all(valor in (None, "") for valor in bruta):
                    continue
                linha = {
                    coluna: (bruta[indice] if indice < len(bruta) else None)
                    for indice, coluna in enumerate(cabecalho)
                    if coluna
                }
                linhas.append(linha)
            return Aba(
                nome=nome,
                cabecalho=[coluna for coluna in cabecalho if coluna],
                linhas=linhas,
                titulos=titulos,
                linha_do_cabecalho=posicao + 1,
            )
        texto = " ".join(str(valor).strip() for valor in valores if valor not in (None, ""))
        if texto:
            titulos.append(texto)
    return None


def _ler_excel(conteudo: bytes) -> list[tuple[str, list[list[object]]]]:
    from openpyxl import load_workbook

    try:
        livro = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    except Exception as erro:
        raise PlanilhaInvalida(f"Não consegui abrir a planilha: {erro}") from erro

    abas = []
    for planilha in livro.worksheets:
        matriz = [list(linha) for linha in planilha.iter_rows(values_only=True)]
        abas.append((planilha.title, matriz))
    livro.close()
    return abas


def _ler_xls_antigo(conteudo: bytes) -> list[tuple[str, list[list[object]]]]:
    import xlrd

    try:
        livro = xlrd.open_workbook(file_contents=conteudo)
    except Exception as erro:
        raise PlanilhaInvalida(f"Não consegui abrir a planilha: {erro}") from erro
    return [
        (planilha.name, [planilha.row_values(numero) for numero in range(planilha.nrows)])
        for planilha in livro.sheets()
    ]


def _ler_csv(conteudo: bytes) -> list[tuple[str, list[list[object]]]]:
    for codificacao in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            texto = conteudo.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise PlanilhaInvalida("Não reconheci a codificação do arquivo.")

    amostra = texto[:4096]
    try:
        dialeto = csv.Sniffer().sniff(amostra, delimiters=",;\t")
    except csv.Error:
        dialeto = csv.excel
        dialeto.delimiter = ";" if amostra.count(";") > amostra.count(",") else ","
    return [("Planilha", [list(linha) for linha in csv.reader(io.StringIO(texto), dialeto)])]


def ler(conteudo: bytes, nome_do_arquivo: str) -> list[Aba]:
    """Devolve as abas que têm um cabeçalho reconhecível."""
    extensao = ("." + nome_do_arquivo.rsplit(".", 1)[-1].lower()) if "." in nome_do_arquivo else ""
    if extensao not in EXTENSOES:
        raise PlanilhaInvalida(
            "Envie um arquivo .xlsx, .xlsm, .xls ou .csv exportado do sistema da escola."
        )
    if not conteudo:
        raise PlanilhaInvalida("O arquivo está vazio.")

    if extensao in {".csv", ".txt"}:
        brutas = _ler_csv(conteudo)
    elif extensao == ".xls":
        brutas = _ler_xls_antigo(conteudo)
    else:
        brutas = _ler_excel(conteudo)

    abas = [aba for nome, matriz in brutas if (aba := _montar_aba(nome, matriz)) and aba.linhas]
    if not abas:
        raise PlanilhaInvalida(
            "Não encontrei uma linha de cabeçalho com nomes de colunas neste arquivo."
        )
    return abas
