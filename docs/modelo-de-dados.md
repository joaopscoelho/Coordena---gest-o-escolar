# Modelo de dados

O destino é o modelo da seção 8 do escopo. Cada fase cria só as tabelas de que precisa,
com uma migração do Alembic por fase.

## O que já existe (fase 0, migração `0001_base`)

| Tabela | Para que serve |
|---|---|
| `escola` | a escola atendida pela instalação; `config_json` guarda os limites ajustáveis (RN10) |
| `usuario` | pessoa da equipe, com perfil, situação, versão da sessão e quem a aprovou |
| `turma` | turma da escola; `codigo_externo` é o código da SEE-MG e a chave das importações |
| `usuario_turma` | quem leciona onde; é o que limita o que o professor enxerga (RF18) |
| `aluno` | dados mínimos do aluno: matrícula, nome, turma, Pé-de-Meia |
| `auditoria` | quem leu e quem alterou o quê, quando e de qual endereço |

## O que entra nas próximas fases

### Fase 1 — conversas

```
conversa(id, escola_id, tipo[canal|grupo|turma|individual], nome, turma_id NULL, fixada)
conversa_membro(conversa_id, usuario_id, ultima_leitura_em, silenciada)
mensagem(id, conversa_id, autor_id NULL, tipo[texto|arquivo_drive|anexo|registro|alerta|sistema],
         conteudo_json, criada_em, editada_em)
mensagem_status(mensagem_id, usuario_id, entregue_em, lida_em)
comunicado_leitura(mensagem_id, usuario_id, confirmado_em)
anexo(id, mensagem_id, nome, tamanho, tipo_mime, caminho_storage)
aviso(id, usuario_id, tipo, texto, link_json, lido_em, criado_em)
push_inscricao(id, usuario_id, endpoint, chaves_json, criado_em)
```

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
