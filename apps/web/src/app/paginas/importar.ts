import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { quando } from '../nucleo/formato';
import { Icone } from '../ui/icone';
import {
  ImportacaoNaLista,
  NOME_DA_FAIXA,
  PreviaDaImportacao,
  TipoImportacao,
} from '../nucleo/modelos';

@Component({
  selector: 'co-importar',
  imports: [FormsModule, RouterLink, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <a class="link" routerLink="/frequencia">‹ Voltar para a frequência</a>
              <h1 class="view-title">Importar planilha</h1>
              <p class="sub">
                Exporte do SIMADE, do DED+ ou do Google Planilhas. Aceita .xlsx, .xlsm, .xls e .csv,
                com várias abas e linhas de título antes do cabeçalho.
              </p>
            </div>
          </div>

          <div class="stepper" aria-label="Etapas">
            <span [class.on]="!previa()" [class.done]="!!previa()"
              ><i>{{ previa() ? '✓' : '1' }}</i
              >Arquivo</span
            >
            <span aria-hidden="true">›</span>
            <span [class.on]="!!previa()"><i>2</i>Conferência</span>
            <span aria-hidden="true">›</span>
            <span><i>3</i>Gráficos</span>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }
          @if (sucesso()) {
            <div class="okbox" role="status"><co-i nome="check" tam="sm" />{{ sucesso() }}</div>
          }

          @if (!previa()) {
            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>O que é esta planilha?</h2>
                  <p>O tipo muda o que o Coordena atualiza na escola.</p>
                </div>
              </div>
              <div class="panel-b">
                <label class="radio">
                  <input type="radio" name="tipo" value="completo" [(ngModel)]="tipo" />
                  <span>
                    <b>Relatório completo da turma</b><br />
                    <small class="muted"
                      >Todos os alunos. Alimenta médias, gráficos e alertas.</small
                    >
                  </span>
                </label>
                <label class="radio" style="margin-top: 10px">
                  <input type="radio" name="tipo" value="busca_ativa" [(ngModel)]="tipo" />
                  <span>
                    <b>Lista de busca ativa</b><br />
                    <small class="muted"
                      >Só alunos em alerta, período curto. Não mexe nas médias da turma.</small
                    >
                  </span>
                </label>

                <div class="drop" style="margin-top: 16px">
                  <b>{{ arquivo() ? arquivo()!.name : 'Escolha a planilha' }}</b>
                  <div class="toolbar">
                    <label class="btn">
                      <co-i nome="upload" tam="sm" />Escolher arquivo
                      <input
                        type="file"
                        class="sr"
                        (change)="escolher($event)"
                        accept=".xlsx,.xlsm,.xls,.csv"
                      />
                    </label>
                    <button
                      class="btn primary"
                      type="button"
                      (click)="conferir()"
                      [disabled]="!arquivo() || conferindo()"
                    >
                      {{ conferindo() ? 'Conferindo…' : 'Conferir antes de aplicar' }}
                    </button>
                  </div>
                  <small class="muted"
                    >O arquivo é lido para gerar os números e não fica guardado no app.</small
                  >
                </div>
              </div>
            </section>

            @if (historico().length) {
              <section class="panel">
                <div class="panel-h">
                  <div>
                    <h2>Importações anteriores</h2>
                    <p>A última aplicada pode ser desfeita.</p>
                  </div>
                </div>
                <div class="panel-b">
                  <ul class="vlist">
                    @for (item of historico(); track item.id) {
                      <li style="align-items: center">
                        <co-i nome="upload" tam="sm" />
                        <span style="flex: 1">
                          {{ item.arquivo_nome }} · {{ item.linhas }} linhas<br />
                          <small class="muted"
                            >{{ item.situacao }} ·
                            {{ quandoFoi(item.aplicada_em ?? item.criado_em) }}
                            @if (item.criado_por) {
                              · {{ item.criado_por.nome }}
                            }
                          </small>
                        </span>
                        @if (item.situacao === 'aplicada' && item.id === ultimaAplicada()) {
                          <button class="btn sm" type="button" (click)="desfazer(item)">
                            <co-i nome="reset" tam="sm" />Desfazer
                          </button>
                        }
                      </li>
                    }
                  </ul>
                </div>
              </section>
            }
          } @else {
            @let p = previa()!;

            <div class="okbox">
              <co-i nome="check" tam="sm" />
              <span
                ><b>{{ p.linhas_validas }} linhas válidas</b> · {{ p.alunos_conhecidos }} alunos
                atualizados ·
                {{ p.alunos_novos.length }}
                {{ p.alunos_novos.length === 1 ? 'aluno novo' : 'alunos novos' }} ·
                {{ p.arquivo_nome }}, abas {{ p.abas.join(', ') }}</span
              >
            </div>

            @if (p.aviso_de_dias_letivos) {
              <div class="warnbox">
                <co-i nome="alert" tam="sm" /><span>{{ p.aviso_de_dias_letivos }}</span>
              </div>
            }

            @if (p.turmas_novas.length) {
              <div class="info-strip">
                <co-i nome="info" tam="sm" />
                <span>Turmas que serão criadas: {{ p.turmas_novas.join(', ') }}</span>
              </div>
            }

            @if (Object.keys(p.faixas).length) {
              <section class="panel">
                <div class="panel-h">
                  <div>
                    <h2>Como a frequência vai ficar</h2>
                    <p>Prévia com os dados desta planilha.</p>
                  </div>
                </div>
                <div class="panel-b">
                  <div class="sb">
                    <div class="sb-row">
                      <span class="sb-t">Alunos</span>
                      <span class="sb-bar">
                        @for (faixa of faixasOrdenadas(p.faixas); track faixa[0]) {
                          <span
                            class="sb-seg"
                            [class]="'sb-seg ' + corDaFaixa(faixa[0])"
                            [style.flex]="faixa[1] + ' 1 0'"
                            [title]="nomeDaFaixa(faixa[0]) + ': ' + faixa[1]"
                            >{{ faixa[1] }}</span
                          >
                        }
                      </span>
                      <span class="sb-m num">{{ p.linhas_validas }}</span>
                    </div>
                  </div>
                  <div class="legend">
                    @for (faixa of faixasOrdenadas(p.faixas); track faixa[0]) {
                      <span
                        ><i class="sw" [class]="'sw ' + corDaFaixa(faixa[0])"></i
                        >{{ nomeDaFaixa(faixa[0]) }}</span
                      >
                    }
                  </div>
                </div>
              </section>
            }

            @if (p.alertas_que_surgem.length || p.alertas_que_somem.length) {
              <div class="row2">
                <section class="panel">
                  <div class="panel-h">
                    <div>
                      <h2>Alertas novos ({{ p.alertas_que_surgem.length }})</h2>
                    </div>
                  </div>
                  <div class="panel-b">
                    @if (p.alertas_que_surgem.length) {
                      <ul class="vlist">
                        @for (item of p.alertas_que_surgem.slice(0, 8); track $index) {
                          <li>
                            <span class="st serious"><co-i nome="alert" />{{ item.tipo }}</span>
                            <span>{{ item.aluno }}</span>
                          </li>
                        }
                      </ul>
                    } @else {
                      <p class="muted" style="margin: 0">Nenhum alerta novo.</p>
                    }
                  </div>
                </section>
                <section class="panel">
                  <div class="panel-h">
                    <div>
                      <h2>Alertas que deixam de existir ({{ p.alertas_que_somem.length }})</h2>
                    </div>
                  </div>
                  <div class="panel-b">
                    @if (p.alertas_que_somem.length) {
                      <ul class="vlist">
                        @for (item of p.alertas_que_somem.slice(0, 8); track $index) {
                          <li>
                            <span class="st good"><co-i nome="check" />{{ item.tipo }}</span>
                            <span>{{ item.aluno }}</span>
                          </li>
                        }
                      </ul>
                    } @else {
                      <p class="muted" style="margin: 0">Nenhum.</p>
                    }
                  </div>
                </section>
              </div>
            }

            @if (p.erros.length) {
              <section class="panel">
                <div class="panel-h">
                  <div>
                    <h2>{{ p.erros.length }} linhas com problema</h2>
                    <p>Essas linhas ficam de fora; o resto é importado normalmente.</p>
                  </div>
                </div>
                <div class="panel-b">
                  <ul class="vlist">
                    @for (linha of p.erros.slice(0, 10); track $index) {
                      <li>
                        <co-i nome="alert" tam="sm" />
                        <span
                          >{{ linha.aba }}, linha {{ linha.numero }}
                          @if (linha.coluna) {
                            , coluna {{ linha.coluna }}
                          }
                          : {{ linha.mensagem }}</span
                        >
                      </li>
                    }
                  </ul>
                </div>
              </section>
            }

            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Colunas reconhecidas</h2>
                  <p>Se o Coordena errou alguma, corrija aqui e confira de novo.</p>
                </div>
              </div>
              <div class="panel-b">
                <div class="tbl-wrap">
                  <table class="tbl map">
                    <thead>
                      <tr>
                        <th>Campo do app</th>
                        <th>Coluna da planilha</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (campo of p.campos; track campo.chave) {
                        <tr>
                          <td>
                            <b>{{ campo.rotulo }}</b>
                            <div class="req">
                              {{ obrigatorio(campo, p.tipo) ? 'obrigatória' : 'opcional' }}
                            </div>
                          </td>
                          <td>
                            <label class="sr" [attr.for]="'mapa-' + campo.chave">{{
                              campo.rotulo
                            }}</label>
                            <select
                              [attr.id]="'mapa-' + campo.chave"
                              [ngModel]="mapa()[campo.chave] ?? ''"
                              (ngModelChange)="mudarColuna(campo.chave, $event)"
                              [name]="'mapa-' + campo.chave"
                            >
                              <option value="">Não tem na planilha</option>
                              @for (coluna of p.cabecalho; track coluna) {
                                <option [value]="coluna">{{ coluna }}</option>
                              }
                            </select>
                          </td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
                <div class="toolbar" style="margin-top: 12px">
                  <button class="btn" type="button" (click)="conferir()">
                    Conferir de novo com estas colunas
                  </button>
                </div>
              </div>
            </section>

            <div class="toolbar">
              <button class="btn" type="button" (click)="cancelar()">Cancelar</button>
              <button
                class="btn primary"
                type="button"
                (click)="aplicar()"
                [disabled]="aplicando() || p.linhas_validas === 0"
              >
                <co-i nome="chart" tam="sm" />{{
                  aplicando() ? 'Aplicando…' : 'Aplicar e ver os gráficos'
                }}
              </button>
            </div>
          }
        </div>
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
    }
  `,
})
export class Importar {
  private readonly api = inject(Api);
  private readonly router = inject(Router);

  protected readonly Object = Object;

  protected readonly tipo = signal<TipoImportacao>('completo');
  protected readonly arquivo = signal<File | null>(null);
  protected readonly previa = signal<PreviaDaImportacao | null>(null);
  protected readonly mapa = signal<Record<string, string>>({});
  protected readonly historico = signal<ImportacaoNaLista[]>([]);

  protected readonly conferindo = signal(false);
  protected readonly aplicando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly sucesso = signal<string | null>(null);

  protected readonly ultimaAplicada = computed(
    () => this.historico().find((item) => item.situacao === 'aplicada')?.id ?? null,
  );

  constructor() {
    void this.carregarHistorico();
  }

  private async carregarHistorico(): Promise<void> {
    try {
      this.historico.set(await firstValueFrom(this.api.get<ImportacaoNaLista[]>('/importacoes')));
    } catch {
      // Histórico é secundário: se falhar, a tela de importar continua servindo.
    }
  }

  protected escolher(evento: Event): void {
    const entrada = evento.target as HTMLInputElement;
    this.arquivo.set(entrada.files?.[0] ?? null);
    this.erro.set(null);
  }

  protected nomeDaFaixa(faixa: string): string {
    return NOME_DA_FAIXA[faixa] ?? faixa;
  }

  /** As cinco faixas do servidor nas três cores do painel. */
  protected corDaFaixa(faixa: string): string {
    if (faixa === 'abaixo_de_50' || faixa === 'entre_50_e_75') {
      return 'critical';
    }
    return faixa === 'entre_75_e_90' ? 'serious' : 'ok';
  }

  protected quandoFoi(iso: string): string {
    return quando(iso);
  }

  protected faixasOrdenadas(faixas: Record<string, number>): [string, number][] {
    const ordem = ['abaixo_de_50', 'entre_50_e_75', 'entre_75_e_90', 'acima_de_90', 'sem_dados'];
    return ordem
      .filter((faixa) => (faixas[faixa] ?? 0) > 0)
      .map((faixa) => [faixa, faixas[faixa]] as [string, number]);
  }

  protected obrigatorio(
    campo: { obrigatorio_no_completo: boolean; obrigatorio_na_busca_ativa: boolean },
    tipo: TipoImportacao,
  ): boolean {
    return tipo === 'busca_ativa'
      ? campo.obrigatorio_na_busca_ativa
      : campo.obrigatorio_no_completo;
  }

  protected mudarColuna(chave: string, coluna: string): void {
    this.mapa.update((atual) => {
      const novo = { ...atual };
      if (coluna) {
        novo[chave] = coluna;
      } else {
        delete novo[chave];
      }
      return novo;
    });
  }

  protected async conferir(): Promise<void> {
    const arquivo = this.arquivo();
    if (!arquivo) {
      return;
    }
    this.conferindo.set(true);
    this.erro.set(null);
    try {
      const corpo = new FormData();
      corpo.append('arquivo', arquivo, arquivo.name);
      corpo.append('tipo', this.tipo());
      if (Object.keys(this.mapa()).length) {
        corpo.append('mapa', JSON.stringify(this.mapa()));
      }
      const resultado = await firstValueFrom(
        this.api.postFormData<PreviaDaImportacao>('/importacoes', corpo),
      );
      this.previa.set(resultado);
      this.mapa.set(resultado.mapa);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui ler a planilha.');
    } finally {
      this.conferindo.set(false);
    }
  }

  protected async aplicar(): Promise<void> {
    const previa = this.previa();
    const arquivo = this.arquivo();
    if (!previa || !arquivo) {
      return;
    }
    this.aplicando.set(true);
    this.erro.set(null);
    try {
      const corpo = new FormData();
      corpo.append('arquivo', arquivo, arquivo.name);
      corpo.append('mapa', JSON.stringify(this.mapa()));
      await firstValueFrom(
        this.api.postFormData(`/importacoes/${previa.importacao_id}/aplicar`, corpo),
      );
      await this.router.navigate(['/frequencia']);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui aplicar.');
    } finally {
      this.aplicando.set(false);
    }
  }

  protected cancelar(): void {
    this.previa.set(null);
    this.mapa.set({});
    this.arquivo.set(null);
  }

  protected async desfazer(item: ImportacaoNaLista): Promise<void> {
    try {
      await firstValueFrom(this.api.post(`/importacoes/${item.id}/desfazer`));
      this.sucesso.set(`Importação de ${item.arquivo_nome} desfeita.`);
      await this.carregarHistorico();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui desfazer.');
    }
  }
}
