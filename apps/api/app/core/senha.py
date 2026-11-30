"""Senha da conta: derivação com scrypt, da biblioteca padrão.

Usamos ``hashlib.scrypt`` em vez de uma dependência externa porque ele já vem
com o Python e é uma função de derivação própria para senha: lenta de propósito
e cara em memória, o que encarece um ataque de força bruta. O formato guardado
é ``scrypt$n$r$p$sal$derivada``, com sal e derivada em base64, para que dê para
trocar os parâmetros depois sem perder as senhas antigas.
"""

import base64
import hashlib
import secrets
import unicodedata

#: Parâmetros de custo. n=2**15 leva por volta de 100 ms num servidor comum.
CUSTO_N = 2**15
BLOCO_R = 8
PARALELO_P = 1
TAMANHO_DO_SAL = 16
TAMANHO_DA_CHAVE = 32

TAMANHO_MINIMO = 10
TAMANHO_MAXIMO = 200

#: Senhas que aparecem em qualquer lista de ataque; não adianta medir força nelas.
OBVIAS = {
    "123456789",
    "1234567890",
    "senha123456",
    "coordena123",
    "escola12345",
    "professor12",
    "qwertyuiop",
    "abcdefghij",
}


def _normalizar(senha: str) -> bytes:
    """NFKC para que a mesma senha digitada com acentos diferentes case."""
    return unicodedata.normalize("NFKC", senha).encode("utf-8")


def criar_hash(senha: str) -> str:
    sal = secrets.token_bytes(TAMANHO_DO_SAL)
    derivada = hashlib.scrypt(
        _normalizar(senha),
        salt=sal,
        n=CUSTO_N,
        r=BLOCO_R,
        p=PARALELO_P,
        dklen=TAMANHO_DA_CHAVE,
        maxmem=2 * CUSTO_N * BLOCO_R * 128,
    )
    return "scrypt${}${}${}${}${}".format(
        CUSTO_N,
        BLOCO_R,
        PARALELO_P,
        base64.b64encode(sal).decode(),
        base64.b64encode(derivada).decode(),
    )


def conferir(senha: str, guardado: str | None) -> bool:
    """Compara em tempo constante. Devolve False para conta sem senha definida."""
    if not guardado:
        return False
    try:
        algoritmo, n, r, p, sal_b64, derivada_b64 = guardado.split("$")
        if algoritmo != "scrypt":
            return False
        sal = base64.b64decode(sal_b64)
        esperada = base64.b64decode(derivada_b64)
        calculada = hashlib.scrypt(
            _normalizar(senha),
            salt=sal,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(esperada),
            maxmem=2 * int(n) * int(r) * 128,
        )
    except (ValueError, TypeError):
        return False
    return secrets.compare_digest(calculada, esperada)


def problema(senha: str, email: str = "", nome: str = "") -> str | None:
    """Diz o que há de errado com a senha, ou None se ela serve.

    A regra segue a recomendação atual: cobrar tamanho em vez de exigir
    mistura de símbolos, que só leva a senhas difíceis de lembrar e fáceis de
    adivinhar.
    """
    if len(senha) < TAMANHO_MINIMO:
        return f"A senha precisa de pelo menos {TAMANHO_MINIMO} caracteres."
    if len(senha) > TAMANHO_MAXIMO:
        return f"A senha pode ter no máximo {TAMANHO_MAXIMO} caracteres."
    if senha.strip() != senha:
        return "A senha não pode começar nem terminar com espaço."
    simples = senha.lower()
    if simples in OBVIAS:
        return "Essa senha é muito comum. Escolha outra."
    if len(set(simples)) < 5:
        return "A senha repete poucos caracteres diferentes. Escolha outra."
    usuario_do_email = email.split("@")[0].lower()
    if usuario_do_email and len(usuario_do_email) >= 4 and usuario_do_email in simples:
        return "A senha não pode conter o seu e-mail."
    for parte in nome.lower().split():
        if len(parte) >= 4 and parte in simples:
            return "A senha não pode conter o seu nome."
    return None
