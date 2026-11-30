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

## D13 — Fixar e silenciar são de cada pessoa, não da conversa

A seção 8 do escopo colocava `fixada` na tabela `conversa`. Na prática, fixar uma
conversa no alto da lista é escolha de quem usa o app: a direção quer o canal de
comunicados fixado, o professor quer a conversa da turma dele. Os dois campos
ficam em `conversa_membro`, junto de `ultima_leitura_em`.

## D14 — Comunicado em tabela própria, não dentro de `conteudo_json`

Um comunicado é uma mensagem no canal da direção, e o texto fica em
`mensagem.conteudo_json` como em qualquer mensagem. Mas título, prazo, pedido de
confirmação e urgência vão para a tabela `comunicado`: são campos consultados em
lista ("o que ainda falta confirmar?", "o que vence esta semana?"), e consultar
dentro de JSON seria lento e dependente do dialeto do banco.

## D15 — Uma fila por conexão no WebSocket

As rotas do FastAPI são síncronas e rodam numa thread do pool; o WebSocket vive no
laço de eventos. Para publicar um evento a partir de uma rota, o gerenciador
guarda uma referência ao laço e usa `call_soon_threadsafe` para empurrar o evento
na fila daquela conexão. Cada conexão tem fila própria, com limite: se um aparelho
travar, o evento é descartado para aquele aparelho e os outros seguem recebendo.

Quando a escola precisar de mais de um processo da API, isso vira um canal de
publicação no Redis. A interface do gerenciador não muda.

## D16 — Push no formato que o service worker do Angular entende

O servidor manda `{"notification": {...}}`, com `onActionClick`, em vez de um JSON
próprio. É o formato que o `ngsw-worker.js` do Angular exibe sozinho e cuja
configuração faz o toque na notificação abrir o app na tela certa — sem escrever e
manter um service worker à mão.

O silêncio combinado (nada das 19h às 7h nem no fim de semana, exceto comunicado
urgente) é uma função pura, `deve_notificar_agora`, testada sem rede e sem banco:
é a regra que, se falhar, acorda a equipe de madrugada.

## D17 — Anexo passa pela API, arquivo do Drive não

Anexo enviado do aparelho é gravado pelo servidor e servido por uma rota que
confere se quem pede participa da conversa. Arquivo do Drive é o contrário: o
navegador fala direto com o Google, com a conta de cada pessoa (D08). São dois
caminhos diferentes de propósito — o primeiro é conteúdo do app, o segundo é
conteúdo da escola, cuja permissão não é nossa para conceder.

## D18 — A planilha é lida no servidor, não no navegador

A tabela da seção 3 do escopo previa SheetJS lendo o Excel no navegador. A fase 2
leu no servidor, com openpyxl e xlrd. O motivo: a validação linha a linha, o
reconhecimento de colunas, a memória do formato por escola e o cálculo dos
alertas já vivem no servidor. Ler no navegador significaria manter dois leitores
e duas versões das mesmas regras — e a divergência entre eles apareceria como um
número errado na tela da direção.

O arquivo continua sem ser guardado (RF34): chega, é lido em memória e some. Fica
só a assinatura do cabeçalho, para lembrar o mapeamento das colunas.

Consequência prática: a prévia e a aplicação recebem o mesmo arquivo. O app
reenvia o que já está no navegador ao confirmar, e o servidor compara a
assinatura do cabeçalho antes de aplicar. Assim não existe estado pendurado
entre os dois passos, e a importação funciona igual com vários processos da API.

## D19 — Retratos, não números sobrescritos

Cada importação grava um `frequencia_snapshot` por aluno em vez de atualizar uma
linha. Três coisas dependem disso: desfazer a última importação (RF33), mostrar a
evolução do aluno ao longo do ano (RF15) e responder "de onde veio este número",
que é a pergunta que a direção faz quando o dado contraria a intuição dela.

## D20 — A lista "BA" abre alertas, mas não fecha

O relatório completo enxerga a turma inteira: se um aluno deixou de estar em
alerta, o alerta fecha. A lista de busca ativa enxerga só quem já está em alerta
num período curto — quem não aparece nela não está "regularizado", apenas não foi
listado. Por isso a importação do tipo `busca_ativa` abre alertas e preserva os
que já existiam, e nunca fecha nada (RF30).

## D21 — Entrada por e-mail e senha, ao lado do Google

A entrada pelo Google depende de a SEE-MG liberar o Coordena no Workspace da rede
(escopo, seção 11), o que não tem data. Em vez de deixar o app esperando, ele
ganhou entrada própria por e-mail e senha. Os dois caminhos chegam ao mesmo
usuário: quem entra pelo Google continua sem senha, e quem tem senha pode passar
a usar o Google depois.

A senha é derivada com `hashlib.scrypt`, da biblioteca padrão. Escolhemos scrypt
em vez de `bcrypt` ou `argon2` por uma razão prática: não acrescenta dependência,
então a imagem da API não muda, e ainda assim é uma função própria para senha —
lenta e cara em memória de propósito. O formato guardado carrega os parâmetros
(`scrypt$n$r$p$sal$derivada`), para dar para aumentar o custo no futuro sem
invalidar as senhas antigas.

Três cuidados na rota de entrada: e-mail desconhecido e senha errada devolvem
exatamente a mesma resposta, senão a tela vira uma forma de descobrir quem tem
conta na escola; o limite de tentativas conta por endereço **e** por e-mail, para
que um ataque distribuído não escape; e toda tentativa recusada vai para a
auditoria. Trocar a senha sobe `sessao_versao`, o que derruba as sessões abertas
em outros aparelhos.

Quem define a senha de alguém é a direção, em *Equipe* — não existe cadastro
aberto, porque a conta de uma escola não deve poder ser criada por quem chega.

## D22 — `dia_do_calendario` em vez de `dia_nao_letivo`

A seção 8 do escopo previa `dia_nao_letivo`. A tabela guarda também o sábado
letivo, que **soma** um dia em vez de tirar, então o nome ficaria mentindo. É uma
tabela de dias marcados no calendário, com um tipo que diz se o dia entra ou sai
da conta.

## D23 — A contagem de dias letivos é função pura

`app/dominio/calendario.py` recebe datas e faixas marcadas e devolve números, sem
banco e sem framework — igual às regras de frequência (D04). É a conta que decide
se o ano fecha os 200 dias da LDB e quantos dias uma falta justificada cobre; se
ela errar, erra o ano inteiro da escola. Vinte testes cobrem o calendário 2026 da
rede, a virada do fim de semana, o feriado no meio da semana e o sábado letivo
caindo dentro de um recesso.

## D24 — Justificar não apaga a falta, e o sistema diz isso na hora

Pela RN06 o atestado justifica a ausência, mas a falta continua contando na
frequência; só as hipóteses da RN07 saem do cálculo. É o engano mais comum na
escola, e o preço dele é alto: um aluno pode ser reprovado por falta enquanto a
secretaria acredita que os atestados resolveram.

Por isso o aviso não fica num manual: ao registrar uma justificativa com motivo
que não sai da conta, a resposta da API traz o texto dizendo isso, e a tela
mostra antes mesmo de salvar, na hora em que o motivo é escolhido.

## D25 — O professor sabe do período, nunca do motivo

Motivo e documento de uma falta justificada são dado de saúde (RF21). O mesmo
endpoint devolve objetos diferentes conforme o perfil: direção, especialista e
secretaria recebem motivo, detalhe, observação e documento; o professor recebe o
período, a contagem de dias letivos e, quando for o caso, o aviso de preparar
atividades domiciliares.

A alternativa — devolver tudo e esconder na tela — deixaria o dado trafegando até
o navegador de quem não pode vê-lo, e um "ver código-fonte" bastaria. A auditoria
registra quem consultou o motivo, separado de quem só viu o período.
