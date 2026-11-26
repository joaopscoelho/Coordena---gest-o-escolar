"""Gera o par de chaves VAPID das notificações push (RF38).

    python -m app.vapid

Copie a saída para o .env. A chave privada é segredo: nunca versione.
"""

import base64

from cryptography.hazmat.primitives.asymmetric import ec


def _base64url(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def gerar() -> tuple[str, str]:
    """Devolve (publica, privada) no formato que o Web Push espera."""
    chave = ec.generate_private_key(ec.SECP256R1())
    numeros = chave.public_key().public_numbers()
    publica = b"\x04" + numeros.x.to_bytes(32, "big") + numeros.y.to_bytes(32, "big")
    privada = chave.private_numbers().private_value.to_bytes(32, "big")
    # py_vapid aceita a privada como base64url dos 32 bytes crus.
    return _base64url(publica), _base64url(privada)


if __name__ == "__main__":
    publica, privada = gerar()
    print("# Cole no .env (e em apps/web/src/ambiente/ambiente.ts a parte publica):")
    print(f"COORDENA_VAPID_PUBLICA={publica}")
    print(f"COORDENA_VAPID_PRIVADA={privada}")
