import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { faixaDeFrequencia, porcentagem, quando } from '../nucleo/formato';
import { AlunoNaFrequencia, ResumoDaFrequencia, TipoAlerta, Turma } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

const NOME_DO_ALERTA: Record<TipoAlerta, string> = {
  reprovacao_por_falta: 'Abaixo de 75%',
  conselho_tutelar: 'Faltas acima de 7,5%',
  busca_ativa: 'Faltas seguidas',
  pe_de_meia: 'Pé-de-Meia em risco',
  media: 'Média baixa',
};

const SEVERIDADE: Record<TipoAlerta, 'critical' | 'serious' | 'warning'> = {
  reprovacao_por_falta: 'critical',
  conselho_tutelar: 'serious',
  busca_ativa: 'serious',
  pe_de_meia: 'warning',
  media: 'warning',
};

const ICONE_DA_SEVERIDADE: Record<string, string> = {
  critical: 'alertc',
  serious: 'alert',
  warning: 'alert',
};

const FILTROS: { valor: string | null; rotulo: string }[] = [
  { valor: '__com_alerta', rotulo: 'Todos os alertas' },
  { valor: 'reprovacao_por_falta', rotulo: 'Abaixo de 75%' },
  { valor: 'conselho_tutelar', rotulo: 'Faltas acima de 7,5%' },
  { valor: 'busca_ativa', rotulo: 'Faltas seguidas' },
  { valor: 'pe_de_meia', rotulo: 'Pé-de-Meia' },
  { valor: 'media', rotulo: 'Média baixa' },
  { valor: null, rotulo: 'Todos os alunos' },
];

/** Geometria do gráfico de pontos, em unidades do viewBox. */
const G = { w: 920, ml: 62, mr: 18, mt: 28, linha: 46, x0: 0.6, x1: 1 };

interface Ponto {
  cx: number;
  cy: number;
  faixa: string;
  rotulo: string;
  id: number;
}

@Component({
  selector: 'co-frequencia',
  imports: [FormsModule, RouterLink, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <h1 class="view-title">Frequência</h1>
              <p class="sub">
                <span class="scope"><co-i nome="eye" tam="sm" />{{ alcance() }}</span>
                @if (resumo()?.ultima_importacao; as importacao) {
                  <span class="import-meta">
                    <co-i nome="upload" tam="sm" />
                    Planilha {{ importacao.arquivo }} importada
                    {{ quando(importacao.aplicada_em) }}
                    @if (importacao.por) {
                      por {{ importacao.por }}
                    }
                  </span>
                } @else {
                  <span class="import-meta">
                    <co-i nome="upload" tam="sm" />Nenhuma planilha importada ainda
                  </span>
                }
              </p>
            </div>
            <div class="toolbar">
              @if (podeConselho()) {
                <a class="btn" routerLink="/conselho-tutelar">
                  <co-i nome="copy" tam="sm" />Lista para o Conselho Tutelar
                </a>
              }
              @if (podeImportar()) {
                <a class="btn primary" routerLink="/frequencia/importar">
                  <co-i nome="upload" tam="sm" />Importar planilha
                </a>
              }
            </div>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }

          <div class="kpis k5">
            <div class="kpi">
              <span class="k-l"><co-i nome="chart" tam="sm" />Frequência média no ano</span>
              <span class="k-v num">{{ media() }}</span>
              <span class="k-n"
                >{{ resumo()?.total_de_alunos ?? 0 }} alunos · {{ resumo()?.com_dados ?? 0 }} com
                dados</span
              >
            </div>
            @for (k of indicadores(); track k.tipo) {
              <button
                class="kpi"
                type="button"
                [attr.aria-pressed]="alertaEscolhido() === k.tipo"
                (click)="alternarAlerta(k.tipo)"
              >
                <span class="k-l">
                  <co-i [nome]="k.icone" tam="sm" [extra]="'s-ico ' + k.sev" />{{ k.rotulo }}
                </span>
                <span class="k-v num">{{ k.valor }}</span>
                <span class="k-n">{{ k.nota }}</span>
              </button>
            }
          </div>

          <div class="filters" role="group" aria-label="Filtros">
            <label class="sr" for="filtro-turma">Turma</label>
            <select
              class="select"
              id="filtro-turma"
              name="turma"
              [ngModel]="turmaEscolhida()"
              (ngModelChange)="trocarTurma($event)"
            >
              <option [ngValue]="null">Todas as turmas</option>
              @for (turma of turmas(); track turma.id) {
                <option [ngValue]="turma.id">{{ turma.nome_exibicao }}</option>
              }
            </select>
            <div class="chips" role="group" aria-label="Tipo de alerta">
              @for (f of filtros; track f.rotulo) {
                <button
                  class="chip"
                  type="button"
                  [attr.aria-pressed]="alertaEscolhido() === f.valor"
                  (click)="escolherAlerta(f.valor)"
                >
                  {{ f.rotulo }}
                </button>
              }
            </div>
          </div>

          <section class="panel" aria-labelledby="titulo-situacao">
            <div class="panel-h">
              <div>
                <h2 id="titulo-situacao">Situação de cada turma</h2>
                <p>Quantos alunos estão em cada faixa de frequência no ano.</p>
              </div>
            </div>
            <div class="panel-b">
              <div class="sb">
                <div class="sb-head">
                  <span>Turma</span>
                  <span>Alunos por faixa de frequência</span>
                  <span class="r">Alunos</span>
                </div>
                @for (linha of situacao(); track linha.turma_id) {
                  <div class="sb-row">
                    <span class="sb-t">{{ linha.nome }}</span>
                    <span
                      class="sb-bar"
                      role="img"
                      [attr.aria-label]="
                        linha.nome +
                        ': ' +
                        linha.critico +
                        ' abaixo de 75%, ' +
                        linha.serio +
                        ' entre 75% e 90%, ' +
                        linha.bom +
                        ' acima de 90%'
                      "
                    >
                      @if (linha.critico) {
                        <span class="sb-seg critical" [style.flex]="linha.critico + ' 1 0'">{{
                          linha.critico
                        }}</span>
                      }
                      @if (linha.serio) {
                        <span class="sb-seg serious" [style.flex]="linha.serio + ' 1 0'">{{
                          linha.serio
                        }}</span>
                      }
                      @if (linha.bom) {
                        <span class="sb-seg ok" [style.flex]="linha.bom + ' 1 0'">{{
                          linha.bom
                        }}</span>
                      }
                    </span>
                    <span class="sb-m num">{{ linha.alunos }}</span>
                  </div>
                }
              </div>
              <div class="legend">
                <span><i class="sw critical"></i>Abaixo de 75%</span>
                <span><i class="sw serious"></i>De 75% a 90%</span>
                <span><i class="sw ok"></i>Acima de 90%</span>
              </div>
            </div>
          </section>

          @if (pontos().length) {
            <section class="panel" aria-labelledby="titulo-grafico">
              <div class="panel-h">
                <div>
                  <h2 id="titulo-grafico">Frequência no ano, aluno por aluno</h2>
                  <p>Cada ponto é um aluno. Clique em um ponto para abrir a ficha.</p>
                </div>
              </div>
              <div class="panel-b">
                <div class="chart-wrap">
                  <svg
                    [attr.viewBox]="'0 0 ' + G.w + ' ' + altura()"
                    role="img"
                    aria-label="Frequência no ano de cada aluno, por turma, com as linhas de 75% e 90%"
                  >
                    <rect
                      [attr.x]="x(G.x0)"
                      [attr.y]="G.mt"
                      [attr.width]="x(0.75) - x(G.x0)"
                      [attr.height]="alturaDoPlote()"
                      fill="color-mix(in srgb, var(--critical) 9%, transparent)"
                    />
                    <rect
                      [attr.x]="x(0.75)"
                      [attr.y]="G.mt"
                      [attr.width]="x(0.9) - x(0.75)"
                      [attr.height]="alturaDoPlote()"
                      fill="color-mix(in srgb, var(--serious) 8%, transparent)"
                    />
                    @for (t of marcas; track t) {
                      <line
                        [attr.x1]="x(t)"
                        [attr.x2]="x(t)"
                        [attr.y1]="G.mt"
                        [attr.y2]="G.mt + alturaDoPlote()"
                        stroke="var(--line)"
                        stroke-width="1"
                      />
                      <text
                        [attr.x]="x(t)"
                        [attr.y]="G.mt + alturaDoPlote() + 19"
                        text-anchor="middle"
                        class="ax"
                      >
                        {{ t * 100 }}%
                      </text>
                    }
                    @for (corte of cortes; track corte.valor) {
                      <line
                        [attr.x1]="x(corte.valor)"
                        [attr.x2]="x(corte.valor)"
                        [attr.y1]="G.mt - 5"
                        [attr.y2]="G.mt + alturaDoPlote()"
                        [attr.stroke]="'var(--' + corte.cor + ')'"
                        stroke-width="2"
                      />
                      <text
                        [attr.x]="x(corte.valor)"
                        [attr.y]="G.mt - 10"
                        text-anchor="middle"
                        class="ax strong"
                      >
                        {{ corte.rotulo }}
                      </text>
                    }
                    @for (linha of situacao(); track linha.turma_id; let i = $index) {
                      @if (i) {
                        <line
                          [attr.x1]="G.ml"
                          [attr.x2]="G.w - G.mr"
                          [attr.y1]="G.mt + G.linha * i"
                          [attr.y2]="G.mt + G.linha * i"
                          stroke="var(--line)"
                          stroke-width="1"
                        />
                      }
                      <text
                        [attr.x]="G.ml - 10"
                        [attr.y]="G.mt + G.linha * i + G.linha / 2 + 4"
                        text-anchor="end"
                        class="ax lab"
                      >
                        {{ linha.nome }}
                      </text>
                    }
                    <g class="dots">
                      @for (ponto of pontos(); track ponto.id) {
                        <g
                          class="dot"
                          tabindex="0"
                          role="button"
                          [attr.aria-label]="ponto.rotulo"
                          (click)="abrirFicha(ponto.id)"
                          (keydown.enter)="abrirFicha(ponto.id)"
                        >
                          <title>{{ ponto.rotulo }}</title>
                          <circle
                            [attr.cx]="ponto.cx"
                            [attr.cy]="ponto.cy"
                            r="12"
                            fill="transparent"
                          />
                          <circle
                            class="dm"
                            [class]="'dm ' + ponto.faixa"
                            [attr.cx]="ponto.cx"
                            [attr.cy]="ponto.cy"
                            r="5"
                          />
                        </g>
                      }
                    </g>
                  </svg>
                </div>
                <div class="legend" aria-label="Legenda">
                  <span
                    ><i class="sw critical"></i>Abaixo de 75%: risco de reprovação por falta</span
                  >
                  <span><i class="sw serious"></i>De 75% a 90%</span>
                  <span><i class="sw ok"></i>Acima de 90%</span>
                </div>
              </div>
            </section>
          }

          <section class="panel" aria-labelledby="titulo-alunos">
            <div class="panel-h">
              <div>
                <h2 id="titulo-alunos">Alunos</h2>
                <p>Ordenados pela gravidade. Clique em um aluno para ver a ficha.</p>
              </div>
              <label class="search" style="height: 36px; width: min(280px, 100%)">
                <span class="sr">Buscar aluno</span>
                <co-i nome="search" tam="sm" />
                <input
                  type="search"
                  name="busca"
                  placeholder="Buscar por nome ou matrícula"
                  [(ngModel)]="busca"
                  (ngModelChange)="recarregarComAtraso()"
                />
              </label>
            </div>
            <div class="panel-b">
              @if (carregando()) {
                <p class="muted" style="margin: 0">Carregando…</p>
              } @else if (alunos().length === 0) {
                <div class="okbox">
                  <co-i nome="check" tam="sm" />
                  <span>Nenhum aluno com esse filtro.</span>
                </div>
              } @else {
                <div class="tbl-wrap alert-table">
                  <table class="tbl">
                    <thead>
                      <tr>
                        <th>Aluno</th>
                        <th class="r">Frequência no ano</th>
                        <th class="r">Faltas</th>
                        <th class="r">Seguidas</th>
                        <th class="r">Média</th>
                        <th>Situação</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (item of alunos(); track item.aluno.id) {
                        <tr
                          class="click"
                          tabindex="0"
                          (click)="abrirFicha(item.aluno.id)"
                          (keydown.enter)="abrirFicha(item.aluno.id)"
                        >
                          <td class="stu">
                            <b>{{ item.aluno.nome }}</b>
                            <small
                              >{{ item.aluno.turma?.nome_exibicao }} ·
                              {{ item.aluno.matricula }}
                              @if (item.busca_ativa) {
                                · busca ativa em andamento
                              }
                            </small>
                          </td>
                          <td class="r">
                            <span class="freqbar">
                              <span class="num">{{ percentual(item) }}</span>
                              <span class="fb"
                                ><i
                                  [class]="faixaDe(item)"
                                  [style.width.%]="larguraDaBarra(item)"
                                ></i
                              ></span>
                            </span>
                          </td>
                          <td class="r num stk">
                            {{ item.retrato?.faltas ?? '—' }}/{{
                              item.retrato?.dias_letivos ?? '—'
                            }}
                            @if (item.retrato?.faltas_justificadas_importadas) {
                              <small
                                >{{ item.retrato?.faltas_justificadas_importadas }} justif.</small
                              >
                            }
                          </td>
                          <td class="r num">{{ item.retrato?.faltas_seguidas ?? 0 }}</td>
                          <td class="r num">{{ item.retrato?.media ?? '—' }}</td>
                          <td>
                            <span class="st-list">
                              @for (alerta of item.alertas; track alerta.tipo) {
                                <span class="st" [class]="'st ' + severidade(alerta.tipo)">
                                  <co-i [nome]="iconeDoAlerta(alerta.tipo)" />{{
                                    nomeDoAlerta(alerta.tipo)
                                  }}
                                </span>
                              }
                            </span>
                          </td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>

                <div class="alert-cards">
                  @for (item of alunos(); track item.aluno.id) {
                    <button class="acard2" type="button" (click)="abrirFicha(item.aluno.id)">
                      <span class="row-between">
                        <b>{{ item.aluno.nome }}</b>
                        <span class="muted">{{ item.aluno.turma?.nome_exibicao }}</span>
                      </span>
                      <span class="muted num" style="font-size: 13px">
                        Frequência {{ percentual(item) }} · {{ item.retrato?.faltas ?? 0 }} faltas
                      </span>
                      <span class="st-list">
                        @for (alerta of item.alertas; track alerta.tipo) {
                          <span class="st" [class]="'st ' + severidade(alerta.tipo)">
                            <co-i [nome]="iconeDoAlerta(alerta.tipo)" />{{
                              nomeDoAlerta(alerta.tipo)
                            }}
                          </span>
                        }
                      </span>
                    </button>
                  }
                </div>
              }
            </div>
          </section>

          <section class="panel" aria-labelledby="titulo-regras">
            <div class="panel-h">
              <div>
                <h2 id="titulo-regras">Como os alertas são calculados</h2>
                <p>As regras rodam a cada importação e a cada falta justificada registrada.</p>
              </div>
            </div>
            <div class="panel-b">
              <ul class="rule-list">
                <li>
                  <span class="st critical"><co-i nome="alertc" />Abaixo de 75%</span>
                  <span>Frequência no ano menor que 75%.</span>
                  <p>Pode levar à reprovação por falta (LDB, art. 24, VI).</p>
                </li>
                <li>
                  <span class="st serious"><co-i nome="alert" />Faltas acima de 7,5%</span>
                  <span>Faltas maiores que 30% do limite de 25%.</span>
                  <p>A escola deve avisar o Conselho Tutelar (LDB, art. 12, VIII).</p>
                </li>
                <li>
                  <span class="st serious"><co-i nome="alert" />Faltas seguidas</span>
                  <span>5 dias letivos seguidos sem vir e sem justificativa.</span>
                  <p>Abre uma busca ativa. Regra da escola, ajustável.</p>
                </li>
                <li>
                  <span class="st warning"><co-i nome="alert" />Pé-de-Meia em risco</span>
                  <span>Participante com menos de 80% de frequência no mês.</span>
                  <p>A parcela do mês fica bloqueada até a média do ano chegar a 80%.</p>
                </li>
                <li>
                  <span class="st warning"><co-i nome="alert" />Média baixa</span>
                  <span>Média parcial abaixo da mínima usada pela escola.</span>
                  <p>Regra da escola, ajustável.</p>
                </li>
                <li>
                  <span class="st info"><co-i nome="note" />Falta justificada</span>
                  <span
                    >Atestado e outros documentos justificam, mas a falta continua contando.</span
                  >
                  <p>
                    Saem da conta só as faltas compensadas ou abonadas previstas em lei: exercícios
                    domiciliares (Decreto-Lei 1.044/1969), gestante (Lei 6.202/1975), guarda
                    religiosa com atividade alternativa (LDB, art. 7º-A) e serviço militar
                    (Decreto-Lei 715/1969).
                  </p>
                </li>
              </ul>
            </div>
          </section>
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
export class Frequencia {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);
  private readonly router = inject(Router);

  protected readonly G = G;
  protected readonly filtros = FILTROS;
  protected readonly marcas = [0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1];
  protected readonly cortes = [
    { valor: 0.75, cor: 'critical', rotulo: '75%' },
    { valor: 0.9, cor: 'serious', rotulo: '90%' },
  ];

  protected readonly resumo = signal<ResumoDaFrequencia | null>(null);
  protected readonly alunos = signal<AlunoNaFrequencia[]>([]);
  protected readonly todos = signal<AlunoNaFrequencia[]>([]);
  protected readonly turmas = signal<Turma[]>([]);
  protected readonly carregando = signal(true);
  protected readonly erro = signal<string | null>(null);

  protected readonly busca = signal('');
  protected readonly turmaEscolhida = signal<number | null>(null);
  protected readonly alertaEscolhido = signal<string | null>('__com_alerta');

  protected readonly podeImportar = computed(() => this.sessao.pode('planilhas.importar'));
  protected readonly podeConselho = computed(() => this.sessao.pode('conselho_tutelar.copiar'));
  protected readonly media = computed(() => porcentagem(this.resumo()?.frequencia_media ?? null));

  protected readonly alcance = computed(() => {
    const usuario = this.sessao.usuario();
    if (usuario?.perfil === 'professor') {
      const nomes = usuario.atribuicoes.map((a) => a.turma.nome_exibicao);
      return nomes.length ? `Suas turmas: ${[...new Set(nomes)].join(', ')}` : 'Suas turmas';
    }
    return 'Todas as turmas';
  });

  protected readonly indicadores = computed(() => {
    const r = this.resumo();
    return [
      {
        tipo: 'reprovacao_por_falta',
        rotulo: 'Abaixo de 75%',
        icone: 'alertc',
        sev: 'critical',
        valor: r?.abaixo_de_75 ?? 0,
        nota: 'risco de reprovação por falta',
      },
      {
        tipo: 'conselho_tutelar',
        rotulo: 'Faltas acima de 7,5%',
        icone: 'alert',
        sev: 'serious',
        valor: r?.conselho_tutelar ?? 0,
        nota: 'avisar o Conselho Tutelar',
      },
      {
        tipo: 'busca_ativa',
        rotulo: 'Busca ativa',
        icone: 'busca',
        sev: 'serious',
        valor: r?.busca_ativa ?? 0,
        nota: 'faltas seguidas sem justificativa',
      },
      {
        tipo: 'pe_de_meia',
        rotulo: 'Pé-de-Meia em risco',
        icone: 'alert',
        sev: 'warning',
        valor: r?.pe_de_meia_em_risco ?? 0,
        nota: 'abaixo de 80% no mês',
      },
    ];
  });

  /** As cinco faixas do servidor viram as três do painel. */
  protected readonly situacao = computed(() =>
    (this.resumo()?.turmas ?? []).map((turma) => {
      const f = turma.faixas ?? {};
      return {
        turma_id: turma.turma_id,
        nome: turma.nome,
        alunos: turma.alunos,
        critico: (f['abaixo_de_50'] ?? 0) + (f['entre_50_e_75'] ?? 0),
        serio: f['entre_75_e_90'] ?? 0,
        bom: f['acima_de_90'] ?? 0,
      };
    }),
  );

  protected readonly alturaDoPlote = computed(() => G.linha * Math.max(1, this.situacao().length));
  protected readonly altura = computed(() => G.mt + this.alturaDoPlote() + 32);

  /** Um ponto por aluno, espalhado dentro da linha da turma. */
  protected readonly pontos = computed<Ponto[]>(() => {
    const turmas = this.situacao();
    const indice = new Map(turmas.map((t, i) => [t.turma_id, i]));
    const saida: Ponto[] = [];
    for (const item of this.todos()) {
      const turmaId = item.aluno.turma?.id;
      const linha = turmaId !== undefined ? indice.get(turmaId) : undefined;
      const fracao = item.retrato?.percentual_presenca;
      if (linha === undefined || fracao === null || fracao === undefined) {
        continue;
      }
      let h = 0;
      for (const letra of item.aluno.matricula) {
        h = (h * 31 + letra.charCodeAt(0)) >>> 0;
      }
      saida.push({
        id: item.aluno.id,
        cx: this.x(fracao),
        cy: G.mt + G.linha * linha + G.linha / 2 + ((h % 23) - 11) * 1.3,
        faixa: faixaDeFrequencia(fracao),
        rotulo: `${item.aluno.nome}: ${porcentagem(fracao)} de frequência`,
      });
    }
    return saida;
  });

  private atraso?: ReturnType<typeof setTimeout>;

  constructor() {
    void this.carregar();
  }

  /** Posição horizontal de uma fração de frequência no gráfico. */
  protected x(valor: number): number {
    const preso = Math.max(G.x0, Math.min(G.x1, valor));
    return G.ml + ((preso - G.x0) / (G.x1 - G.x0)) * (G.w - G.ml - G.mr);
  }

  private async carregar(): Promise<void> {
    this.carregando.set(true);
    try {
      const [resumo, turmas, todos] = await Promise.all([
        firstValueFrom(this.api.get<ResumoDaFrequencia>('/frequencia/resumo')),
        firstValueFrom(this.api.get<Turma[]>('/turmas')),
        firstValueFrom(this.api.get<AlunoNaFrequencia[]>('/frequencia/alunos')),
      ]);
      this.resumo.set(resumo);
      this.turmas.set(turmas);
      this.todos.set(todos);
      await this.carregarAlunos();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui carregar.');
    } finally {
      this.carregando.set(false);
    }
  }

  protected recarregarComAtraso(): void {
    clearTimeout(this.atraso);
    this.atraso = setTimeout(() => void this.carregarAlunos(), 300);
  }

  protected trocarTurma(valor: number | null): void {
    this.turmaEscolhida.set(valor);
    void this.carregarAlunos();
  }

  protected escolherAlerta(valor: string | null): void {
    this.alertaEscolhido.set(valor);
    void this.carregarAlunos();
  }

  protected alternarAlerta(tipo: string): void {
    this.escolherAlerta(this.alertaEscolhido() === tipo ? '__com_alerta' : tipo);
  }

  protected async carregarAlunos(): Promise<void> {
    const parametros = new URLSearchParams();
    if (this.busca().trim()) {
      parametros.set('q', this.busca().trim());
    }
    if (this.turmaEscolhida() !== null) {
      parametros.set('turma', String(this.turmaEscolhida()));
    }
    const alerta = this.alertaEscolhido();
    if (alerta === '__com_alerta') {
      parametros.set('com_alerta', 'true');
    } else if (alerta) {
      parametros.set('alerta', alerta);
    }
    const consulta = parametros.toString();
    try {
      this.alunos.set(
        await firstValueFrom(
          this.api.get<AlunoNaFrequencia[]>(`/frequencia/alunos${consulta ? '?' + consulta : ''}`),
        ),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui carregar os alunos.');
    }
  }

  protected percentual(item: AlunoNaFrequencia): string {
    const valor = item.retrato?.percentual_presenca ?? null;
    return valor === null ? '—' : porcentagem(valor, 1);
  }

  protected larguraDaBarra(item: AlunoNaFrequencia): number {
    return Math.round((item.retrato?.percentual_presenca ?? 0) * 100);
  }

  protected faixaDe(item: AlunoNaFrequencia): string {
    const valor = item.retrato?.percentual_presenca;
    return valor === null || valor === undefined ? '' : faixaDeFrequencia(valor);
  }

  protected nomeDoAlerta(tipo: TipoAlerta): string {
    return NOME_DO_ALERTA[tipo] ?? tipo;
  }

  protected severidade(tipo: TipoAlerta): string {
    return SEVERIDADE[tipo] ?? 'warning';
  }

  protected iconeDoAlerta(tipo: TipoAlerta): string {
    return ICONE_DA_SEVERIDADE[this.severidade(tipo)] ?? 'alert';
  }

  protected quando(iso: string | null): string {
    return iso ? quando(iso) : '';
  }

  protected abrirFicha(alunoId: number): void {
    void this.router.navigate(['/alunos', alunoId]);
  }
}
