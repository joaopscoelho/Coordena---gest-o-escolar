# Mudancas

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versionamento semantico.

## [Nao publicado]

## [0.1.0] - 2026-11-25

### Adicionado

- Fase 0 (Base) do projeto Coordena.
- Monorepo com `apps/api` (FastAPI), `apps/web` (Angular 22 PWA), `infra/` e `docs/`.
- Docker Compose com MySQL 8.4, API e web; integracao continua no GitHub Actions.
- Entrada com a conta Google institucional (RF01), bloqueio de dominio nao
  autorizado, perfil pendente no primeiro acesso (RF02), sessao em cookie
  `HttpOnly` com renovacao e saida de todos os dispositivos (RF03).
- Perfis de acesso: direcao, especialista, secretaria, professor e pendente.
- Cadastro de turmas (com leitura do codigo da SEE-MG), alunos e aprovacao de
  usuarios pela direcao, com atribuicao de turmas.
- Trilha de auditoria de leitura e alteracao dos dados sensiveis.
- Regras de negocio RN01 a RN08 como funcoes puras, com testes.
