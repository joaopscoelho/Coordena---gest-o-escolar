# Coordena: escopo e requisitos do projeto

> Aplicativo de comunicação e acompanhamento de frequência para escolas da rede estadual de Minas Gerais.
> Protótipo aprovado pela equipe: https://claude.ai/artifact/XzHiHkTGkWL6SPHiT9zJBW
> Documento base para o desenvolvimento. Versão 1.4 (27/11/2026) — nome definido como **Coordena**; fases 0 a 3 implementadas.

---

## 1. Contexto e problema

- A escola já tem um Google Drive bem organizado, mas os professores não usam. A comunicação acaba espalhada no WhatsApp pessoal.
- A direção acompanha a frequência em planilhas exportadas de sistemas da SEE-MG (SIMADE, DED+ e painéis), sem alertas automáticos e sem histórico das ações.
- **Não há API pública do SIMADE nem do DED+.** Os dados de alunos entram no app por importação de planilha.

## 2. Objetivo

Um app web instalável no celular (PWA), com cara de aplicativo de mensagens, que:

1. reúne a comunicação da equipe (mensagens, grupos por turma e comunicados oficiais com confirmação de leitura);
2. mostra os arquivos do Drive da escola respeitando as permissões que cada pessoa já tem nas pastas;
3. transforma a planilha de frequência em gráficos e alertas (Conselho Tutelar, reprovação por falta, busca ativa, Pé-de-Meia);
4. registra faltas justificadas, ações de busca ativa e o calendário letivo da escola.

## 3. Stack definida

| Camada | Tecnologia | Observações |
|---|---|---|
| Front-end | Angular 22 + PWA | Componentes standalone, Signals, change detection sem zone.js |
| Back-end | FastAPI (Python 3.12+) | Pydantic v2, SQLAlchemy 2, Alembic, openpyxl e xlrd para ler planilhas |
| Banco | MySQL 8.4 | `utf8mb4`, UTC no banco e fuso `America/Sao_Paulo` tratado na aplicação |
| Tempo real | WebSocket no FastAPI | Entrega de mensagens, digitando, confirmações de leitura |
| Notificações | Web Push (VAPID, `pywebpush`) | No iPhone, só com o app adicionado à tela de início (iOS 16.4+). Chaves: `python -m app.vapid` |
| Arquivos do app | Disco hoje, armazenamento compatível com S3 depois | Anexos de mensagens e documentos de faltas justificadas; trocar só a função que grava |
| Autenticação | Login com Google (OpenID Connect) | O back-end valida o ID token e emite a sessão do app em cookie `HttpOnly` |
| Drive | Google Drive API chamada do navegador, com o token de cada pessoa | Os arquivos não passam pelo servidor |
| Infra de desenvolvimento | Docker Compose (api, web, mysql) | CI no GitHub Actions |

## 4. Perfis e permissões

| Perfil | Vê | Pode fazer |
|---|---|---|
| Direção | Tudo | Publicar comunicados, criar grupos, gerir calendário, importar planilhas, registrar faltas justificadas, abrir busca ativa, copiar lista do Conselho Tutelar, liberar acesso a arquivos, aprovar usuários |
| Especialista em Educação Básica | Frequência de todas as turmas | Busca ativa, faltas justificadas, lista do Conselho Tutelar, registros |
| Secretaria | Frequência de todas as turmas | Importar planilhas, registrar faltas justificadas, cadastrar turmas e alunos |
| Professor | Só as turmas em que leciona | Mensagens, confirmar leitura, registros de observação e contato com a família; vê que a falta foi justificada, **sem o motivo** |

- Permissões dos **arquivos** vêm do próprio Drive, nunca do app.
- Permissões das **conversas e dados de alunos** vêm do app (perfil + atribuição de turmas).
- Alunos e famílias ficam **fora do escopo** desta fase: contas de menores da rede ficam bloqueadas para apps de terceiros não configurados.

## 5. Módulos e requisitos funcionais

Legenda: ✅ no ar · 🔒 depende da liberação do app no Google Workspace da SEE-MG.

### 5.1 Entrada e conta
- ✅ RF01: Entrar com a conta Google institucional. Bloquear contas fora do domínio autorizado.
- ✅ RF02: Primeiro acesso cria o usuário com perfil pendente; a direção aprova e define perfil e turmas.
- ✅ RF03: Sessão com expiração e renovação; sair em todos os dispositivos.

### 5.2 Conversas (mensageria própria)
- ✅ RF04: Lista de conversas com busca, filtros (todas, não lidas, turmas, pessoas), fixadas e contagem de não lidas.
- ✅ RF05: Tipos de conversa: canal de comunicados da direção (só a direção publica), grupos da equipe, grupo por turma (criado a partir da atribuição de aulas, sem alunos) e conversa individual.
- ✅ RF06: Mensagens com texto, anexo do dispositivo e registro sobre aluno. *(o link de arquivo do Drive depende da liberação do app no Google Workspace)*
- ✅ RF07: Status enviado, entregue e lido; indicador de digitando, pelo WebSocket.
- 🔒 RF08: Ao compartilhar arquivo do Drive, avisar quem da conversa não tem acesso e permitir dar acesso de leitura (se quem compartilha for editor).
- 🔒 RF09: Pedido de acesso a arquivo, que chega a quem gerencia a pasta.

### 5.3 Comunicados
- ✅ RF10: Comunicado com título, texto, prazo opcional e opção de pedir confirmação de leitura.
- ✅ RF11: Direção vê quem confirmou, quem falta e manda lembrete.

### 5.4 Frequência
- ✅ RF12: Indicadores: frequência média, abaixo de 75%, faltas acima de 7,5%, Pé-de-Meia em risco, faltas justificadas.
- ✅ RF13: Gráfico "Situação de cada turma" (alunos por faixa de frequência) e evolução de cada aluno ao longo das importações.
- ✅ RF14: Lista de alunos com alerta, filtros por turma e tipo, busca por nome ou matrícula.
- ✅ RF15: Ficha do aluno com números, alertas explicados, faltas justificadas e histórico de ações.
- ✅ RF16: Busca ativa: abrir, registrar contatos com a família, encerrar; o registro vai para o grupo da turma.
- ✅ RF17: Copiar a relação para o Conselho Tutelar, indicando quantas faltas foram justificadas.
- ✅ RF18: Professor só vê as turmas dele (já valendo para turmas e alunos).

### 5.5 Faltas justificadas
- ✅ RF19: Registrar período (datas), motivo, documento (foto ou PDF) e observação; o app conta os dias letivos do período pelo calendário.
- ✅ RF20: Avisar os professores da turma sem mostrar o motivo. Para exercícios domiciliares, avisar que é preciso preparar atividades.
- ✅ RF21: Motivo e documento visíveis só para direção, especialista e secretaria (dado de saúde, LGPD).
- ✅ RF22: Impedir sobreposição de períodos e avisar quando o período tem mais dias do que faltas registradas.

### 5.6 Calendário letivo
- ✅ RF23: Cadastro do calendário anual: início, fim, trimestres, feriados, recessos, dias sem aula, sábados letivos.
- ✅ RF24: Eventos (reunião, prazo, avaliação, conselho de classe, evento da escola) com público e opção de avisar no canal de comunicados.
- ✅ RF25: Contagem de dias letivos (ano, até hoje, restantes, por trimestre) e alerta se o ano ficar abaixo de 200.
- ✅ RF26: Avisos automáticos de eventos dos próximos dias.
- 🔒 RF27 (opcional): Sincronizar com o Google Agenda da escola.

### 5.7 Importação de planilhas
- ✅ RF28: Aceitar `.xlsx`, `.xls`, `.xlsm` e `.csv`; várias abas; linhas de título antes do cabeçalho.
- ✅ RF29: Reconhecer colunas pelo nome e permitir ajustar o mapeamento; lembrar o formato para as próximas importações.
- ✅ RF30: **Dois tipos de importação**:
  - **Relatório completo da turma** (todos os alunos): alimenta gráficos, médias e alertas.
  - **Lista de busca ativa** (só alunos em alerta, período curto): abre ou atualiza alertas de busca ativa, sem mexer nas médias da turma.
- ✅ RF31: Validar linha a linha, mostrar erros, prévia do gráfico e alertas que surgem ou deixam de existir antes de aplicar.
- ✅ RF32: Quando não houver coluna de dias letivos, o sistema calcula o período por `faltas ÷ (1 − % presença)`, pela mediana das linhas; com o calendário cadastrado, a contagem dos períodos de justificativa sai dele.
- ✅ RF33: Desfazer a última importação; histórico de importações (quem, quando, arquivo, resultado).
- ✅ RF34: Guardar só os campos necessários; não armazenar o arquivo original.

### 5.8 Arquivos (Drive da escola)
- 🔒 RF35: Navegar no Drive compartilhado da escola com a conta de cada pessoa; o app só lista o que o Drive já permite.
- 🔒 RF36: Busca, abrir no Drive, compartilhar em conversa, ver quem tem acesso.

### 5.9 Avisos e notificações
- ✅ RF37: Central de avisos: comunicados pendentes, mensagens e menções. *(pedidos de acesso a arquivo chegam quando o Drive estiver conectado)*
- ✅ RF38: Notificação push; silenciar das 19h às 7h e nos fins de semana (exceto comunicado urgente). *(a preferência de resumo diário já é guardada; o envio do resumo depende de um agendador no servidor, que entra junto da implantação)*

## 6. Regras de negócio

Todas implementadas em `apps/api/app/dominio/frequencia.py`, com testes em
`apps/api/testes/test_regras_frequencia.py`.

| Código | Regra | Base |
|---|---|---|
| RN01 | Frequência abaixo de 75% no ano: risco de reprovação por falta | LDB, art. 24, VI |
| RN02 | Faltas acima de 7,5% dos dias letivos (30% do limite de 25%): avisar o Conselho Tutelar | LDB, art. 12, VIII |
| RN03 | 5 dias letivos seguidos sem vir e sem justificativa: abrir busca ativa (ajustável pela escola) | Regra da escola |
| RN04 | Pé-de-Meia: menos de 80% no mês bloqueia a parcela; ela é liberada se a média do ano chegar a 80% | Regras do programa |
| RN05 | Média parcial abaixo de 60: alerta de média (ajustável) | Regra da escola |
| RN06 | Não existe abono geral de faltas: atestado justifica, mas a falta continua contando | Legislação educacional |
| RN07 | Saem da conta: exercícios domiciliares (Decreto-Lei 1.044/1969), gestante (Lei 6.202/1975), guarda religiosa com atividade alternativa (LDB, art. 7º-A, Lei 13.796/2019) e serviço militar (Decreto-Lei 715/1969) | Legislação |
| RN08 | Dias letivos vêm do calendário da escola (mínimo de 200 por ano) | LDB, art. 24, I |
| RN09 | Ano letivo 2026 da rede: início 4/2, recesso 20 a 31/7, recesso 13 a 16/10, fim 18/12, modelo trimestral | Calendário SEE-MG 2026 |
| RN10 | Limites das regras RN03 e RN05 ficam em configuração por escola (`escola.config_json`) | — |

**Pendentes de confirmação com a SEE-MG ou a escola:** se falta justificada conta para o Pé-de-Meia; se o DED+ já registra justificativas e exporta essa coluna.

## 7. Formatos de planilha conhecidos

### 7.1 Lista de busca ativa ("BA", enviada pela direção em 23/11/2026)
- Uma aba (`Export`), baixada do Google Planilhas como `.xlsm`, sem macros.
- Colunas: `ID Aluno`, `Estudante`, `Turma`, `% presença` (fração 0 a 1), `Faltas seguidas`, `Faltas totais`.
- Só alunos abaixo de 75% no período; período de cerca de 30 dias letivos (calculado por `faltas ÷ (1 − % presença)`).
- Turma no formato `1º EM REG 5 - 2079510` e `9º EF AF REG 1 - 2084339`: série, etapa, número da turma e **código da turma (usar como chave)**. A leitura desse formato já está implementada em `app/servicos/turma_codigo.py`.
- Não traz: dias letivos, faltas do mês, justificadas, média, Pé-de-Meia.

### 7.2 Relatório completo (formato do protótipo)
- Uma aba por turma; colunas: matrícula, nome, dias letivos, faltas no ano, faltas justificadas, dias e faltas do mês de referência, faltas consecutivas, média parcial, Pé-de-Meia.
- **A confirmar:** formato real que o SIMADE ou o DED+ exporta (pedir à secretaria um arquivo só com o cabeçalho).

## 8. Modelo de dados

Ver [`modelo-de-dados.md`](modelo-de-dados.md), com o que já existe e o que entra em cada fase.

## 9. API

O esboço REST + WebSocket do documento original continua valendo. O que já está no ar:

```
POST   /auth/google                 troca o ID token do Google pela sessão do app
GET    /me
POST   /auth/sair                   POST /auth/sair-todos
GET    /usuarios                    GET /usuarios/pendentes   PATCH /usuarios/{id}
GET    /turmas                      POST /turmas              PATCH /turmas/{id}
GET    /alunos?turma=&q=            POST /alunos              PATCH /alunos/{id}
GET    /alunos/{id}
GET    /saude

GET    /conversas?q=&tipo=&nao_lidas=   POST /conversas
GET    /conversas/{id}                  PATCH /conversas/{id}       (fixar, silenciar)
GET    /conversas/{id}/mensagens?antes_de=&limite=
POST   /conversas/{id}/mensagens        POST /conversas/{id}/leitura
POST   /anexos                          GET  /anexos/{id}
GET    /comunicados                     POST /comunicados
POST   /comunicados/{id}/confirmacao    GET  /comunicados/{id}/leituras
POST   /comunicados/{id}/lembrete
GET    /avisos                          GET  /avisos/contagem
POST   /avisos/lidos                    POST /avisos/{id}/lido
GET    /push/chave-publica              POST/DELETE /push/inscricoes
GET/PUT /push/preferencias

GET    /frequencia/resumo?turma=        GET /frequencia/alunos?turma=&alerta=&q=&com_alerta=
GET    /alunos/{id}/frequencia          POST /alunos/{id}/registros
POST   /importacoes (prévia)            POST /importacoes/{id}/aplicar
POST   /importacoes/{id}/desfazer       GET  /importacoes
GET    /importacoes/mapeamentos
GET    /buscas-ativas                   POST /buscas-ativas
POST   /buscas-ativas/{id}/registros    PATCH /buscas-ativas/{id}
GET    /conselho-tutelar/relacao

GET    /calendario/{ano}                POST /calendario
POST   /calendario/{ano}/dias           DELETE /calendario/{ano}/dias/{id}
GET    /calendario/{ano}/eventos        POST /calendario/{ano}/eventos
DELETE /calendario/{ano}/eventos/{id}   POST /calendario/{ano}/avisos
GET    /calendario/{ano}/hoje
POST   /faltas-justificadas/conferir
POST   /alunos/{id}/faltas-justificadas GET /alunos/{id}/faltas-justificadas
WS     /ws                          eventos: conectado, mensagem.nova, mensagem.status,
                                    digitando, aviso.novo, conversa.atualizada
```

A documentação interativa fica em `/docs` quando a API não está em produção.

## 10. Requisitos não funcionais

- **LGPD:** dados de menores e de saúde. Acesso mínimo por perfil; documentos de justificativa com acesso restrito; auditoria de leitura e alteração; nada de dados reais em repositório, testes ou ambientes de demonstração (usar dados fictícios).
- **Segurança:** HTTPS, cookies `HttpOnly` e `SameSite`, CSRF por double submit cookie, limites de taxa na entrada, validação de upload (tipo e tamanho), segredos fora do código.
- **Desempenho:** abrir conversa em menos de 1 s com rede 4G; importação de 1.000 linhas em menos de 5 s.
- **Acessibilidade:** WCAG 2.1 AA, foco visível, contraste, uso por teclado.
- **Responsivo:** celular primeiro; tema claro e escuro.
- **Disponibilidade:** backups diários do MySQL; restauração testada.

## 11. Dependências externas e autorizações

| Item | Situação |
|---|---|
| Login com Google institucional | Depende de a SEE-MG liberar o app no Google Workspace da rede (app interno ou app confiável) |
| Ler o Drive da escola | Escopo restrito do Drive: verificação do Google ou liberação pela SEE-MG |
| Google Agenda (opcional) | Permissão adicional do Google |
| Dados do SIMADE/DED+ | Sem API pública; importação de planilha. Integração direta só com acordo com a SEE-MG |

Enquanto a liberação não vier, o desenvolvimento roda com um client ID próprio e um domínio de teste controlado pela equipe.

## 12. Fora do escopo desta fase

- Acesso de alunos e famílias.
- Integração automática com SIMADE/DED+.
- Lançamento de notas e chamada no app (continua no DED+).
- App nativo nas lojas (o PWA cobre o uso no celular).

## 13. Entregas (fases)

| Fase | Conteúdo | Situação |
|---|---|---|
| 0. Base | Repositório, Docker Compose, CI, autenticação Google, perfis, cadastro de turmas e usuários | ✅ entregue |
| 1. Conversas | Mensageria em tempo real, grupos por turma, comunicados com confirmação, avisos e push | ✅ entregue |
| 2. Frequência | Importação (dois tipos), gráficos, alertas, ficha do aluno, busca ativa, lista do Conselho Tutelar | ✅ entregue |
| 3. Justificadas e calendário | Faltas justificadas com documento, calendário letivo e eventos | ✅ entregue |
| 4. Drive | Navegação com permissões, compartilhamento em conversa, pedidos de acesso | a fazer |
| 5. Piloto | Uma escola, 2 ou 3 turmas, um trimestre, com dados reais só em produção | a fazer |

## 14. Repositório e versionamento

- Monorepo: `apps/web` (Angular), `apps/api` (FastAPI), `infra/` (Docker, CI), `docs/`.
- Branches: `main` protegida; trabalho em `feat/…`, `fix/…`, `chore/…`; tudo entra por pull request com revisão.
- Commits no padrão Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`).
- CI em todo PR: lint, testes (pytest e testes do Angular), build e migrações do Alembic contra um MySQL de verdade.
- Versões com tags semânticas (`v0.1.0`) e `CHANGELOG.md`.
- Definição de pronto: código revisado, testes passando, migração incluída, documentação atualizada, sem dados reais.

## 15. Perguntas em aberto

1. De qual sistema a direção exporta a lista "BA"? De que data a que data vale a "% presença"?
2. Existe um relatório com **todos** os alunos da turma no mesmo sistema? Em que formato?
3. O DED+ registra falta justificada? Exporta essa coluna?
4. Falta justificada conta para o Pé-de-Meia? (confirmar com a SEE-MG)
5. Onde o sistema vai rodar (servidor da escola, nuvem, SRE) e quem administra?
6. Quem aprova o app no Google Workspace da SEE-MG?

> Resolvido: o nome do produto é **Coordena** (pergunta 7 da versão 1.0).

As perguntas 1, 2 e 3 afinam o importador de planilhas. As 5 e 6 travam o piloto. A 4 muda a regra RN04 e dá para seguir com o comportamento atual até a resposta chegar.
