# Mudancas

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versionamento semantico.

## [Nao publicado]

## [0.2.0] - 2026-11-26

### Adicionado

- Fase 1 (Conversas).
- Conversas da equipe com entrega em tempo real por WebSocket: canal de
  comunicados da direcao, grupos da equipe, grupo por turma montado a partir da
  atribuicao de aulas e conversa individual (RF04, RF05).
- Mensagens com texto, anexo do aparelho e registro sobre aluno, com validacao de
  tipo e tamanho de arquivo e checagem de acesso ao aluno (RF06).
- Status enviado, entregue e lido, contagem de nao lidas, fixar e silenciar
  conversa, e indicador de digitando (RF04, RF07).
- Comunicados oficiais com titulo, prazo, pedido de confirmacao de leitura e
  marca de urgente; a direcao ve quem confirmou, quem falta e manda lembrete
  (RF10, RF11).
- Central de avisos e notificacoes Web Push com VAPID, respeitando o silencio das
  19h as 7h e nos fins de semana, com excecao para comunicado urgente (RF37, RF38).
- Gerador de chaves VAPID: `python -m app.vapid`.
- Telas do app: lista de conversas com busca e filtros, tela de conversa, publicacao
  e acompanhamento de comunicados, central de avisos e ajuste de notificacoes.
- 164 testes na API e 15 no web.

### Alterado

- `fixada` e `silenciada` passaram a ser de cada participante, nao da conversa.
- Comunicado ganhou tabela propria, em vez de campos dentro de `conteudo_json`.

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
