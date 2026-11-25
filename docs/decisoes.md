# Decisões técnicas

Registro curto de cada escolha e do motivo. Serve para que, meses depois, ninguém
precise adivinhar por que o sistema é assim.

## D01 — Sessão em cookie `HttpOnly`, não token no `localStorage`

O app roda no celular de professores e na máquina compartilhada da secretaria. Token
guardado em `localStorage` é legível por qualquer script da página e sobrevive a quem
esquece a sessão aberta. A sessão vai num cookie `HttpOnly`, `SameSite=Lax`, com prazo
de 12 horas e renovação automática no último terço do tempo.

Como cookie é enviado pelo navegador sozinho, entra a proteção contra CSRF: um segundo
cookie, legível pelo JavaScript, que o front-end copia para o cabeçalho
`X-Coordena-CSRF`. O servidor compara os dois (*double submit cookie*).

## D02 — "Sair de todos os dispositivos" pela coluna `sessao_versao`

O token carrega a versão da sessão do usuário. Aumentar o número na tabela invalida, no
mesmo instante, tudo o que já foi emitido — sem precisar de lista de tokens revogados
nem de Redis. É também o que acontece quando a direção desativa alguém.

## D03 — Tudo em UTC no banco, fuso só na aplicação

MySQL guarda `DATETIME` sem fuso. Gravar horário de Brasília cria ambiguidade e erro na
virada do dia. O banco recebe UTC; `app/core/tempo.py` converte para
`America/Sao_Paulo` na hora de mostrar, e `hoje_na_escola()` é o que decide qual é "o
dia de hoje" para contagem de dias letivos.

## D04 — Regras da legislação em funções puras

RN01 a RN08 vêm de lei (LDB, Decreto-Lei 1.044/1969, Lei 6.202/1975, regras do
Pé-de-Meia). Ficam em `app/dominio/frequencia.py`, sem banco e sem FastAPI, cada uma com
a base legal no comentário e com teste próprio. Assim a parte jurídica do sistema pode
ser conferida por quem entende de legislação educacional, mesmo sem ler o resto do
código, e muda num lugar só quando a norma mudar.

Decisão ligada: **não existe abono geral de faltas** (RN06). Atestado justifica a falta,
mas a falta continua contando na frequência. Só saem da conta as hipóteses legais da
RN07. Essa distinção é a que mais gera confusão na escola, por isso está explícita no
código e nos testes.

## D05 — O código da turma da SEE-MG é a chave

As planilhas trazem a turma como `1º EM REG 5 - 2079510`. O número depois do traço
identifica a turma nos sistemas da rede e é estável; o nome, não. `turma.codigo_externo`
guarda esse número e é a chave das importações da fase 2. `app/servicos/turma_codigo.py`
lê o texto inteiro e separa série, etapa, modalidade e número.

## D06 — Importação de planilha, não integração

Não há API pública do SIMADE nem do DED+. Em vez de raspar tela ou automatizar login
(frágil e de legalidade duvidosa), os dados entram por planilha exportada pela própria
escola. Integração direta fica para quando houver acordo com a SEE-MG.

## D07 — Uma escola por instalação, com o modelo já preparado para várias

Toda tabela tem `escola_id` e as consultas filtram por ela, mas nesta fase cada
instalação atende uma escola — é o que o piloto pede, e é o que simplifica a conversa
sobre quem administra o servidor. O dia em que a rede quiser uma instalação para várias
escolas, o modelo não muda.

## D08 — Perfis no app, permissões de arquivo no Drive

O app decide quem vê conversa e dado de aluno. Quem vê **arquivo** é o Google Drive, com
a conta de cada pessoa, e a chamada à API do Drive sai do navegador: o arquivo não passa
pelo servidor. Isso evita que o Coordena se torne um jeito de furar a permissão que a
escola já configurou nas pastas.

## D09 — `Enum` como texto, não `ENUM` nativo do MySQL

`sa.Enum(..., native_enum=False)` grava `VARCHAR` com `CHECK`. Acrescentar um perfil
deixa de exigir `ALTER TABLE` em tabela grande, e os testes rodam em SQLite na memória,
em segundo, sem precisar de MySQL no CI para a maior parte do que importa. A migração
ainda é conferida contra um MySQL de verdade na integração contínua.

## D10 — Angular sem zone.js, com signals

Mudança de detecção *zoneless* e estado em signals. Menos JavaScript no pacote inicial
(importa no 4G da escola) e estado previsível sem `RxJS` espalhado pela interface. O
`RxJS` fica só na borda do HTTP.

## D11 — PWA em vez de app nativo

Não há verba nem equipe para manter app em duas lojas, e a atualização em loja depende de
revisão. O PWA instala na tela de início, funciona offline para leitura e recebe push —
no iPhone, desde que adicionado à tela de início (iOS 16.4 ou mais novo).

## D12 — Auditoria desde a primeira fase

A tabela `auditoria` registra leitura de ficha de aluno, mudança de cadastro e tentativa
de entrada recusada. Em sistema que lida com dado de menor e de saúde, auditoria não é
item para depois: é o que permite responder quem viu o quê, caso alguém pergunte.
