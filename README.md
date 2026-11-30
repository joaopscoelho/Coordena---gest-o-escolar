# Coordena

Aplicativo de comunicação da equipe e acompanhamento de frequência para escolas da
rede estadual de Minas Gerais. Instalável no celular (PWA), com cara de aplicativo
de mensagens.

O documento de escopo completo está em [`docs/escopo.md`](docs/escopo.md); as decisões
técnicas e o porquê de cada uma estão em [`docs/decisoes.md`](docs/decisoes.md).

**Fase atual: 3 (Justificadas e calendário).** Já funcionam:

- entrada com a conta institucional do Google, aprovação de usuários pela direção,
  perfis de acesso, turmas pelo código da SEE-MG, alunos e trilha de auditoria;
- conversas da equipe em tempo real — canal de comunicados da direção, grupos,
  grupo por turma montado a partir da atribuição de aulas e conversa individual;
- mensagens com texto, anexo e registro sobre aluno, com recibo de entrega e leitura;
- comunicados com prazo e confirmação de leitura, com lembrete para quem falta;
- central de avisos e notificação push, respeitando o silêncio da noite e do fim de semana;
- importação das planilhas do SIMADE/DED+ com prévia, correção de colunas e desfazer;
- painel de frequência com indicadores, situação de cada turma e ficha do aluno;
- alertas automáticos (reprovação por falta, Conselho Tutelar, busca ativa, Pé-de-Meia);
- busca ativa do começo ao fim, com cada passo registrado no grupo da turma;
- relação do Conselho Tutelar com texto pronto para copiar;
- calendário letivo com trimestres, feriados e sábados letivos, contando os 200 dias;
- faltas justificadas com documento, contadas pelo calendário, com o motivo restrito
  a quem pode vê-lo.

As regras de frequência previstas na legislação (RN01 a RN08) estão codificadas como
funções puras, com um teste por regra e a base legal citada no código.

## Como rodar

### Com Docker (caminho mais curto)

```bash
cp .env.example .env     # preencha COORDENA_GOOGLE_CLIENT_ID e COORDENA_EMAILS_DIRECAO
docker compose up --build
```

- App: <http://localhost:4200>
- API e documentação interativa: <http://localhost:8000/docs>
- Banco: MySQL em `localhost:3306`

As migrações rodam sozinhas quando a API sobe. Para criar dados fictícios de
desenvolvimento (uma escola, três turmas, equipe e alunos inventados):

```bash
make semear
```

### Sem Docker

```bash
# API
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export COORDENA_BANCO_URL="mysql+pymysql://coordena:coordena@localhost:3306/coordena?charset=utf8mb4"
alembic upgrade head
uvicorn app.main:app --reload

# Web (em outro terminal)
cd apps/web
npm install
npm start
```

## Entrada com o Google

A entrada usa OpenID Connect: o navegador obtém o ID token do Google e a API valida a
assinatura, o público e o domínio institucional antes de abrir a sessão.

1. No [Google Cloud Console](https://console.cloud.google.com/apis/credentials), crie um
   **ID do cliente OAuth** do tipo *Aplicativo da Web*.
2. Em origens JavaScript autorizadas, inclua `http://localhost:4200` (e o endereço de
   produção quando houver).
3. Coloque o client ID em dois lugares:
   - `.env` → `COORDENA_GOOGLE_CLIENT_ID`
   - `apps/web/src/ambiente/ambiente.ts` → `googleClientId`
4. Em `.env`, ajuste `COORDENA_DOMINIOS_AUTORIZADOS` para o domínio da rede e coloque o
   seu e-mail em `COORDENA_EMAILS_DIRECAO` — assim o primeiro acesso já entra como
   direção e consegue aprovar os demais.

## Notificações push

```bash
cd apps/api && python -m app.vapid    # gera o par de chaves
```

Cole `COORDENA_VAPID_PUBLICA` e `COORDENA_VAPID_PRIVADA` no `.env`. Sem elas o app
funciona normalmente, apenas sem notificação fora da tela — a API avisa o front-end
que o push está desligado.

O padrão combinado com a escola é não incomodar ninguém das 19h às 7h nem nos fins de
semana; só comunicado marcado como **urgente** pela direção atravessa esse silêncio.
Cada pessoa ajusta o seu em *Conta*. No iPhone, a notificação só chega com o app
adicionado à tela de início (iOS 16.4 ou mais novo).

Enquanto o app não estiver liberado no Google Workspace da SEE-MG, a entrada funciona com
contas de um domínio de teste que você controle (ver `docs/escopo.md`, seção 11).

## Entrar no app

Há dois caminhos, e os dois levam à mesma conta:

**E-mail e senha.** É o caminho que funciona hoje, sem depender de ninguém. A
direção define a senha de cada pessoa da equipe em *Equipe*, e a pessoa troca a
senha depois em *Minha conta*. A senha é guardada derivada com `scrypt`, da
biblioteca padrão do Python — nunca em claro. Trocar ou redefinir a senha encerra
as sessões abertas nos outros aparelhos.

**Conta Google da escola.** É o caminho desejado, porque reaproveita as
permissões que a pessoa já tem no Drive. Depende de a SEE-MG liberar o Coordena
no Google Workspace da rede (ver `docs/escopo.md`, seção 11).

Com o client ID preenchido em `apps/web/src/ambiente/ambiente.ts`, quem desenha o
botão é o próprio script do Google: a marca, o texto e o tema escuro vêm dele e
seguem as diretrizes de marca do Google, que pedem que ninguém recrie o ícone.
Sem o client ID, a tela mostra um botão do próprio Coordena, com o ícone de
pessoa, escrito "Entrar com a conta Google da escola" — honesto quanto ao que
ele faz hoje, e sem imitar a marca de ninguém.

Para montar uma instalação de teste com dados fictícios:

```bash
docker compose up --build
make semear          # escola fictícia com 126 alunos, 5 turmas e 2 importações
```

O semeador imprime no fim o e-mail e a senha para entrar. A mesma senha vale para
as nove contas fictícias, uma de cada perfil, para você comparar o que cada uma
enxerga.

O semeador não roda sobre um banco que já tem dados — ele avisa e sai, sem mexer
em nada. Se o banco já existe e o que falta é só a senha de acesso (o caso de
quem atualizou o app depois que a entrada por senha passou a existir), use:

```bash
docker compose exec api python -m app.contas listar
docker compose exec api python -m app.contas senha --todos uma-senha-boa
```

`listar` mostra cada conta, o perfil e se ela já tem senha. `senha` define a
senha sem apagar nada; `--todos` faz isso para todas de uma vez, o que só faz
sentido numa instalação de teste.

Um roteiro curto de demonstração:

1. Entre como **Marina Fictícia da Silva** (direção) e abra **Frequência**: os
   indicadores, a situação de cada turma e a lista do pior para o melhor.
2. Toque no primeiro aluno: a ficha mostra os números, os alertas com a base legal
   e a evolução ao longo das importações.
3. Volte e abra **Ver a relação do Conselho Tutelar**: o texto já sai pronto para
   colar no ofício.
4. Em **Frequência › Importar planilha**, envie uma planilha e veja a prévia antes
   de aplicar — e o botão de desfazer no histórico.
5. Entre como **Rui Imaginário Costa** (especialista), filtre por busca ativa, abra
   uma e registre um contato: o registro aparece no grupo da turma, em **Conversas**.
6. Em **Calendário**, mostre os 207 dias letivos de 2026, os trimestres e o sábado
   letivo que soma um dia.
7. Na ficha de um aluno, registre uma falta justificada: o sistema conta os dias
   letivos pelo calendário e avisa que atestado não tira a falta da conta.
8. Entre como **Paulo Inventado Rocha** (professor) para mostrar que ele só enxerga
   as turmas dele — e que vê o período da justificativa, nunca o motivo.

> Em desenvolvimento, o app e a API precisam estar no mesmo hostname (os dois em
> `localhost`). O cookie de sessão é `SameSite=Lax`: entre `127.0.0.1` e `localhost`
> o navegador trata como sites diferentes e não envia o cookie.

## Estrutura

```
apps/api/        FastAPI, SQLAlchemy 2, Alembic
  app/core/      configuração, segurança da sessão, perfis, auditoria, dependências
  app/modelos/   tabelas do banco
  app/rotas/     endpoints REST
  app/dominio/   regras de frequência (RN01 a RN08), sem banco e sem framework
  app/servicos/  token do Google, código de turma, conversas, mensagens, comunicados,
                 push, leitura de planilha, mapeamento de colunas, importação,
                 alertas, frequência e busca ativa
  app/tempo_real.py  entrega de eventos pelo WebSocket
  migracoes/     migrações do Alembic
  testes/        pytest (284 testes)
apps/web/        Angular 22, standalone, signals, change detection sem zone.js, PWA
  src/app/nucleo/    sessão, cliente da API, guardas, tempo real, avisos, push, formatações
  src/app/paginas/   entrada, pendente, início, conversas, conversa, comunicados,
                     avisos, frequência, importar, ficha do aluno, conselho
                     tutelar, calendário, turmas, equipe, conta
  src/app/layout/    casca do app com a barra inferior
infra/           Dockerfiles e inicialização do MySQL
docs/            escopo, decisões e modelo de dados
```

## Comandos úteis

| Comando | O que faz |
|---|---|
| `make subir` | sobe tudo com Docker Compose |
| `make testes` | roda os testes da API e do web |
| `make lint` | confere lint e formatação |
| `make migrar` | aplica as migrações |
| `make nova-migracao m="texto"` | cria uma migração a partir dos modelos |
| `make semear` | gera os dados fictícios de desenvolvimento |
| `cd apps/api && python -m app.vapid` | gera as chaves das notificações |

## Perfis de acesso

| Perfil | Vê | Pode fazer |
|---|---|---|
| Direção | tudo | aprovar usuários, gerir turmas, e tudo o que vem nas próximas fases |
| Especialista | frequência de todas as turmas | busca ativa, faltas justificadas, registros |
| Secretaria | frequência de todas as turmas | importar planilhas, cadastrar turmas e alunos |
| Professor | só as turmas em que leciona | conversas, confirmar leitura, registros |

Quem entra pela primeira vez fica com perfil **pendente** e sem acesso a dado nenhum até
a direção liberar.

## Dados pessoais (LGPD)

O sistema lida com dados de menores e, nas faltas justificadas, com dados de saúde.
Três regras valem desde já:

- **Nenhum dado real** entra no repositório, nos testes ou em ambiente de demonstração.
  Para desenvolver, use `make semear`, que cria pessoas inventadas.
- Toda leitura de ficha de aluno e toda alteração de cadastro vai para a tabela
  `auditoria`, com quem fez, quando e de qual endereço.
- O motivo e o documento de uma falta justificada ficam visíveis apenas para direção,
  especialista e secretaria. O professor vê que a falta foi justificada, nunca o motivo.

## Próximas fases

| Fase | Conteúdo |
|---|---|
| 4 | Arquivos do Drive da escola com as permissões de cada pessoa |
| 5 | Piloto em uma escola, 2 ou 3 turmas, um trimestre |
