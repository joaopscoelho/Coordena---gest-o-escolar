# Mudancas

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versionamento semantico.

## [Nao publicado]

## [0.4.0] - 2026-11-27

### Adicionado

- Fase 3 (Justificadas e calendario).
- Calendario letivo com trimestres, feriados, recessos, dias sem aula e sabados
  letivos; contagem de dias letivos do ano, ate hoje e restantes, com alerta
  quando o ano nao fecha os 200 dias da LDB (RF23, RF25).
- Eventos do calendario com publico e opcao de publicar no canal de comunicados;
  aviso automatico dos eventos dos proximos dias (RF24, RF26).
- Faltas justificadas com periodo, motivo, documento e observacao; os dias
  letivos do periodo saem do calendario da escola (RF19).
- Aviso aos professores da turma com o periodo, sem o motivo; para exercicios
  domiciliares, com o lembrete de preparar atividades (RF20).
- Motivo e documento restritos a direcao, especialista e secretaria, com
  auditoria separada de quem consultou o motivo (RF21).
- Bloqueio de periodos sobrepostos e aviso quando o periodo tem mais dias
  letivos do que as faltas registradas na importacao (RF22).
- Calendario 2026 da rede no semeador, com feriados e dois sabados letivos.

### Corrigido

- Datas sem hora apareciam um dia antes: `new Date('2026-02-04')` e meia-noite em
  UTC, que no horario de Brasilia ainda e dia 3. O calendario letivo e os
  periodos de falta justificada mostravam a data errada.

## [0.3.0] - 2026-11-27

### Adicionado

- Fase 2 (Frequencia).
- Importacao de planilhas .xlsx, .xlsm, .xls e .csv, com varias abas e linhas de
  titulo antes do cabecalho (RF28).
- Reconhecimento automatico das colunas, ajuste manual e memoria do formato por
  escola, pela assinatura do cabecalho (RF29).
- Dois tipos de importacao: relatorio completo da turma e lista de busca ativa,
  com regras diferentes de abertura e fechamento de alertas (RF30).
- Previa antes de aplicar: erros linha a linha, alunos e turmas novos, faixas de
  frequencia e quais alertas surgem ou deixam de existir (RF31).
- Calculo dos dias letivos do periodo quando a planilha nao traz a coluna, por
  `faltas / (1 - % presenca)`, usando a mediana das linhas (RF32).
- Desfazer a ultima importacao e historico de quem importou o que (RF33).
- Painel com indicadores, situacao de cada turma e lista de alunos com filtros
  por turma, tipo de alerta e busca por nome ou matricula (RF12 a RF14).
- Ficha do aluno com numeros, alertas explicados com a base legal, evolucao ao
  longo das importacoes e historico (RF15).
- Busca ativa: abrir, registrar contatos com a familia e encerrar com resultado;
  cada passo vai para o grupo da turma (RF16).
- Relacao do Conselho Tutelar com texto pronto para copiar, indicando quantas
  faltas foram justificadas (RF17).
- Semeador de demonstracao: escola ficticia com 126 alunos, cinco turmas, duas
  importacoes e buscas ativas em andamento.
- Modo de demonstracao (`COORDENA_MODO_DEMONSTRACAO`), que permite entrar sem
  Google; desligado por padrao e recusado em producao.

### Alterado

- A planilha passou a ser lida no servidor, e nao no navegador com SheetJS
  (ver docs/decisoes.md, D18).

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
