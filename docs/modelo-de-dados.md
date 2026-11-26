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

## O que entra nas próximas fases

### Fase 2 — frequência

```
importacao(id, escola_id, tipo[completo|busca_ativa], arquivo_nome, data_exportacao,
           periodo_inicio, periodo_fim, linhas, erros_json, criado_por, criado_em, desfeita_em)
mapeamento_colunas(id, escola_id, assinatura_cabecalho, mapa_json)
frequencia_snapshot(id, importacao_id, aluno_id, dias_letivos, faltas,
                    faltas_justificadas_importadas, dias_mes, faltas_mes, faltas_seguidas,
                    media, percentual_presenca)
alerta(id, aluno_id, tipo, severidade, aberto_em, resolvido_em, importacao_id)
busca_ativa(id, aluno_id, aberta_por, aberta_em, status, encerrada_em, resultado)
registro_aluno(id, aluno_id, tipo[observacao|contato|ocorrencia|busca|justificativa],
               texto, autor_id, criado_em, mensagem_id NULL)
```

`frequencia_snapshot` guarda o retrato de cada importação em vez de sobrescrever números:
é o que permite desfazer a última importação (RF33) e mostrar a evolução do aluno.

### Fase 3 — justificadas e calendário

```
falta_justificada(id, aluno_id, inicio, fim, dias_letivos, motivo, documento_anexo_id NULL,
                  observacao, criado_por, criado_em)
calendario(id, escola_id, ano, inicio, fim)
periodo(id, calendario_id, nome, inicio, fim)
dia_nao_letivo(id, calendario_id, inicio, fim, nome, tipo)
evento(id, calendario_id, inicio, fim, titulo, tipo, hora, publico, criado_por)
```

`falta_justificada.motivo` e o documento são dado de saúde: acesso restrito a direção,
especialista e secretaria (RF21), e toda leitura passa pela auditoria.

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
