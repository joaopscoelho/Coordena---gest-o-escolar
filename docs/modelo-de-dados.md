# Modelo de dados

O destino é o modelo da seção 8 do escopo. Cada fase cria só as tabelas de que precisa,
com uma migração do Alembic por fase.

## O que já existe

### Fase 0 — migração `0001_base`

| Tabela | Para que serve |
|---|---|
| `escola` | a escola atendida pela instalação; `config_json` guarda os limites ajustáveis (RN10) |
| `usuario` | pessoa da equipe, com perfil, situação, versão da sessão e quem a aprovou |
| `turma` | turma da escola; `codigo_externo` é o código da SEE-MG e a chave das importações |
| `usuario_turma` | quem leciona onde; é o que limita o que o professor enxerga (RF18) |
| `aluno` | dados mínimos do aluno: matrícula, nome, turma, Pé-de-Meia |
| `auditoria` | quem leu e quem alterou o quê, quando e de qual endereço |

### Fase 1 — migração `0002_conversas`

| Tabela | Para que serve |
|---|---|
| `conversa` | canal de comunicados, grupo da equipe, grupo de turma ou conversa individual |
| `conversa_membro` | quem participa, com `ultima_leitura_em`, `silenciada` e `fixada` (ver D13) |
| `mensagem` | o que foi dito; `conteudo_json` muda conforme o tipo |
| `comunicado` | título, prazo, pedido de confirmação e urgência de um comunicado (ver D14) |
| `mensagem_status` | entregue e lido, por pessoa (RF07) |
| `comunicado_leitura` | confirmação explícita de leitura e data do lembrete (RF11) |
| `anexo` | arquivo enviado do aparelho; a mesma tabela servirá o documento de justificativa |
| `aviso` | central de avisos (RF37) |
| `push_inscricao` | aparelhos inscritos para notificação |
| `preferencia_notificacao` | silêncio noturno, fim de semana e resumo diário, por pessoa |

Duas diferenças em relação à seção 8 do escopo, ambas explicadas em
[`decisoes.md`](decisoes.md): `fixada` saiu de `conversa` para `conversa_membro`
(D13) e o comunicado ganhou tabela própria (D14).

A participação nas conversas não é cadastrada à mão: `app/servicos/conversas.py`
recalcula quem entra no canal e nos grupos de turma a partir do perfil e da
atribuição de aulas, na entrada de cada pessoa e quando a direção muda perfil ou
turmas.

### Fase 2 — migração `0003_frequencia`

| Tabela | Para que serve |
|---|---|
| `importacao` | cada planilha processada: tipo, situação, linhas, erros e resumo do que mudou |
| `mapeamento_colunas` | o formato de planilha de cada escola, lembrado pela assinatura do cabeçalho |
| `frequencia_snapshot` | o retrato dos números de um aluno numa importação (ver D19) |
| `alerta` | alerta aberto sobre um aluno; fecha sozinho quando a situação melhora |
| `busca_ativa` | acompanhamento de quem parou de vir, da abertura ao resultado |
| `registro_aluno` | histórico do aluno: observação, contato com a família, ocorrência |

O arquivo da planilha não é guardado em lugar nenhum (RF34). O que fica é o
retrato dos números e a assinatura do cabeçalho.

### Fase 3 — migração `0004_calendario`

| Tabela | Para que serve |
|---|---|
| `calendario` | o ano letivo da escola: início e fim |
| `periodo` | trimestres (ou bimestres), com a contagem de dias de cada um |
| `dia_do_calendario` | feriados, recessos, dias sem aula e sábados letivos (ver D22) |
| `evento` | reunião, prazo, avaliação, conselho de classe, com público e aviso |
| `falta_justificada` | período, motivo, documento e os dias letivos que ele cobre |

`falta_justificada.motivo` e o documento são dado de saúde: só direção,
especialista e secretaria enxergam (RF21, D25).

## O que entra nas próximas fases

### Fase 4 — arquivos

```
pedido_acesso_drive(id, solicitante_id, arquivo_drive_id, status, criado_em, resolvido_em)
```

Nenhuma permissão de arquivo é guardada aqui: quem decide é o Drive.

## Convenções

- Chaves primárias `INT AUTO_INCREMENT`; `utf8mb4` em tudo.
- Datas e horas em UTC, convertidas na aplicação (decisão D03).
- `*_json` usa o tipo `JSON` do MySQL 8.
- Toda tabela de dado de aluno tem `escola_id`, e toda consulta filtra por ela.
