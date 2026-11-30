"""Ver e arrumar as contas de acesso, sem apagar nada do banco.

Serve para o caso em que a escola já tem dados e alguém precisa entrar: o
semeador não roda sobre um banco com dados, então as contas criadas antes da
entrada por senha ficam sem senha definida e ninguém consegue entrar.

    python -m app.contas listar
    python -m app.contas senha direcao@exemplo.test uma-senha-boa
    python -m app.contas senha --todos uma-senha-boa
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import senha as cofre
from app.core.tempo import agora_utc
from app.db.sessao import obter_fabrica
from app.modelos import Usuario


def listar(sessao: Session | None = None) -> int:
    propria = sessao is None
    sessao = sessao or obter_fabrica()()
    try:
        contas = list(sessao.scalars(select(Usuario).order_by(Usuario.perfil, Usuario.nome)))
        if not contas:
            print("Nenhuma conta no banco. Rode: python -m app.semear", file=sys.stderr)
            return 1

        print(f"{len(contas)} contas no banco:\n")
        print(f"  {'E-MAIL':<30} {'PERFIL':<14} {'SENHA':<12} NOME")
        print(f"  {'-' * 30} {'-' * 14} {'-' * 12} {'-' * 24}")
        sem_senha = 0
        for conta in contas:
            if conta.senha_hash:
                situacao = "definida"
            else:
                situacao = "SEM SENHA"
                sem_senha += 1
            if not conta.ativo:
                situacao = "desativada"
            print(f"  {conta.email:<30} {str(conta.perfil):<14} {situacao:<12} {conta.nome}")

        if sem_senha:
            print(
                f"\n{sem_senha} conta(s) sem senha não conseguem entrar. Para definir a senha "
                "de todas de uma vez:\n"
                "  python -m app.contas senha --todos uma-senha-boa",
                file=sys.stderr,
            )
        return 0
    finally:
        if propria:
            sessao.close()


def definir(
    email: str | None, nova: str, todas: bool, sessao: Session | None = None
) -> int:
    propria = sessao is None
    sessao = sessao or obter_fabrica()()
    try:
        if todas:
            alvos = list(sessao.scalars(select(Usuario)))
        else:
            alvo = sessao.scalar(select(Usuario).where(Usuario.email == (email or "").lower()))
            if alvo is None:
                print(f"Não achei nenhuma conta com o e-mail {email}.", file=sys.stderr)
                print("Veja as que existem com: python -m app.contas listar", file=sys.stderr)
                return 1
            alvos = [alvo]

        for alvo in alvos:
            problema = cofre.problema(nova, email=alvo.email, nome=alvo.nome)
            if problema:
                print(f"{alvo.email}: {problema}", file=sys.stderr)
                return 1

        for alvo in alvos:
            alvo.senha_hash = cofre.criar_hash(nova)
            alvo.senha_definida_em = agora_utc()
            # Derruba as sessões abertas com a senha anterior.
            alvo.sessao_versao += 1
            sessao.add(alvo)
        sessao.commit()

        if todas:
            print(f"Senha definida para as {len(alvos)} contas.", file=sys.stderr)
            print(f"Entre com {alvos[0].email} e a senha que você escolheu.", file=sys.stderr)
        else:
            print(f"Senha definida para {alvos[0].nome} ({alvos[0].email}).", file=sys.stderr)
        return 0
    finally:
        if propria:
            sessao.close()


def main() -> int:
    analisador = argparse.ArgumentParser(
        prog="python -m app.contas", description="Ver e arrumar as contas de acesso."
    )
    comandos = analisador.add_subparsers(dest="comando", required=True)
    comandos.add_parser("listar", help="mostra as contas e quais já têm senha")

    definir_senha = comandos.add_parser("senha", help="define a senha de uma conta")
    definir_senha.add_argument("email", nargs="?", help="e-mail da conta")
    definir_senha.add_argument("nova", help="a senha nova")
    definir_senha.add_argument(
        "--todos", action="store_true", help="define a mesma senha para todas as contas"
    )

    argumentos = analisador.parse_args()
    if argumentos.comando == "listar":
        return listar()
    if not argumentos.todos and not argumentos.email:
        print("Informe o e-mail da conta, ou use --todos.", file=sys.stderr)
        return 1
    return definir(argumentos.email, argumentos.nova, argumentos.todos)


if __name__ == "__main__":
    raise SystemExit(main())
