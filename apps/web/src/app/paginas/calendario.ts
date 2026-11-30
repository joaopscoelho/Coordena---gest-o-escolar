import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import {
  DiaNoResumo,
  EventoResumo,
  NOME_DO_TIPO_DE_DIA,
  NOME_DO_TIPO_DE_EVENTO,
  ResumoDoCalendario,
  TipoDeDia,
  TipoDeEvento,
} from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

const DIAS_DA_SEMANA = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
const MESES = [
  'janeiro',
  'fevereiro',
  'março',
  'abril',
  'maio',
  'junho',
  'julho',
  'agosto',
  'setembro',
  'outubro',
  'novembro',
  'dezembro',
];
const SEMANA_LONGA = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];

/** Cor de cada tipo de evento: identidade, não estado. */
const COR_DO_EVENTO: Record<TipoDeEvento, string> = {
  reuniao: 'ev1',
  prazo: 'ev2',
  conselho_de_classe: 'ev2',
  avaliacao: 'ev3',
  evento_da_escola: 'ev4',
  outro: 'ev0',
};

interface Celula {
  iso: string;
  dia: number;
  vazia: boolean;
  letivo: boolean;
  fimDeSemana: boolean;
  sabadoLetivo: boolean;
  tipoNaoLetivo: string;
  nomeNaoLetivo: string;
  hoje: boolean;
  eventos: EventoResumo[];
}

@Component({
  selector: 'co-calendario',
  imports: [FormsModule, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <h1 class="view-title">Calendário</h1>
              <p class="sub">
                <span class="scope"><co-i nome="cal" tam="sm" />Ano letivo {{ ano() }}</span>
                @if (calendario(); as c) {
                  <span>De {{ dataCurta(c.inicio) }} a {{ dataCurta(c.fim) }}</span>
                }
              </p>
            </div>
            <div class="toolbar">
              <label class="sr" for="escolha-do-ano">Ano</label>
              <select
                class="select"
                id="escolha-do-ano"
                name="ano"
                [ngModel]="ano()"
                (ngModelChange)="trocarAno($event)"
              >
                @for (a of anos; track a) {
                  <option [ngValue]="a">{{ a }}</option>
                }
              </select>
              @if (podeGerir()) {
                <button class="btn primary" type="button" (click)="abrirNovoEvento()">
                  <co-i nome="plus" tam="sm" />Novo evento
                </button>
              }
            </div>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }

          @if (!calendario()) {
            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Nenhum calendário cadastrado para {{ ano() }}</h2>
                  <p>
                    O calendário aprovado pela SRE é cadastrado uma vez por ano pela direção. Os
                    dias letivos daqui entram na conta da frequência e na conferência das planilhas.
                  </p>
                </div>
              </div>
            </section>
          } @else {
            <div class="cal-stats panel">
              <span
                ><b class="num">{{ calendario()?.dias_letivos }}</b> dias letivos no ano
                <span
                  class="st"
                  [class]="'st ' + (calendario()?.fecha_o_minimo ? 'good' : 'critical')"
                >
                  <co-i [nome]="calendario()?.fecha_o_minimo ? 'check' : 'alertc'" />
                  {{
                    calendario()?.fecha_o_minimo
                      ? 'cumpre os 200 da LDB'
                      : 'faltam ' + calendario()?.faltam_para_o_minimo + ' para os 200 da LDB'
                  }}
                </span>
              </span>
              <span
                ><b class="num">{{ calendario()?.ate_hoje }}</b> já dados ·
                <b class="num">{{ calendario()?.restantes }}</b> restantes</span
              >
              @for (p of calendario()?.periodos ?? []; track p.id) {
                <span
                  >{{ p.nome }}: {{ p.dias_letivos }} dias
                  <span class="tri-bar" aria-hidden="true"
                    ><i [style.width.%]="progresso(p.dias_letivos)"></i
                  ></span>
                </span>
              }
            </div>

            <div class="cal-wrap">
              <section class="panel" aria-labelledby="titulo-do-mes">
                <div class="cal-nav">
                  <button
                    class="icon-btn"
                    type="button"
                    aria-label="Mês anterior"
                    [disabled]="mes() <= 0"
                    (click)="mudarMes(-1)"
                  >
                    <co-i nome="back" />
                  </button>
                  <h2 id="titulo-do-mes">{{ MESES[mes()] }} de {{ ano() }}</h2>
                  <button
                    class="icon-btn"
                    type="button"
                    aria-label="Próximo mês"
                    [disabled]="mes() >= 11"
                    (click)="mudarMes(1)"
                  >
                    <co-i nome="right" />
                  </button>
                </div>

                <div class="cal-grid" role="grid">
                  @for (d of DIAS_DA_SEMANA; track d) {
                    <span class="cal-wd">{{ d }}</span>
                  }
                  @for (celula of celulas(); track celula.iso + celula.dia) {
                    @if (celula.vazia) {
                      <span class="cday vazio" aria-hidden="true"></span>
                    } @else {
                      <button
                        type="button"
                        class="cday"
                        [class.let]="celula.letivo"
                        [class.nolet]="!celula.letivo"
                        [class.we]="celula.fimDeSemana && !celula.sabadoLetivo"
                        [class.sab]="celula.sabadoLetivo"
                        [class.feriado]="celula.tipoNaoLetivo === 'feriado'"
                        [class.recesso]="celula.tipoNaoLetivo === 'recesso'"
                        [class.semaula]="celula.tipoNaoLetivo === 'sem_aula'"
                        [class.today]="celula.hoje"
                        [class.sel]="celula.iso === diaEscolhido()"
                        [attr.aria-pressed]="celula.iso === diaEscolhido()"
                        [attr.aria-label]="rotuloLongo(celula.iso)"
                        (click)="diaEscolhido.set(celula.iso)"
                      >
                        <span class="cd-n num">{{ celula.dia }}</span>
                        @if (celula.nomeNaoLetivo) {
                          <span class="cd-off">{{ celula.nomeNaoLetivo }}</span>
                        }
                        <span class="pills">
                          @for (evento of celula.eventos.slice(0, 2); track evento.id) {
                            <span
                              class="pill"
                              [class]="'pill ' + cor(evento.tipo)"
                              [title]="evento.titulo"
                              >{{ evento.titulo }}</span
                            >
                          }
                          @if (celula.eventos.length > 2) {
                            <span class="more">+{{ celula.eventos.length - 2 }}</span>
                          }
                        </span>
                      </button>
                    }
                  }
                </div>

                <div class="legend" style="padding: 0 14px 14px">
                  <span><i class="sw2 let"></i>Dia letivo</span>
                  <span><i class="sw2 nolet"></i>Feriado ou recesso</span>
                  <span><i class="sw2 sab"></i>Sábado letivo</span>
                  <span><i class="sw2 ev1"></i>Reunião</span>
                  <span><i class="sw2 ev2"></i>Prazo e conselho de classe</span>
                  <span><i class="sw2 ev3"></i>Avaliação</span>
                  <span><i class="sw2 ev4"></i>Evento da escola</span>
                </div>
              </section>

              <div class="cal-side">
                <section class="panel" aria-live="polite">
                  <div class="panel-h">
                    <div>
                      <h2 style="text-transform: none">{{ rotuloLongo(diaEscolhido()) }}</h2>
                      <p>{{ situacaoDoDia() }}</p>
                    </div>
                  </div>
                  <div class="panel-b">
                    @if (eventosDoDia().length) {
                      <ul class="vlist">
                        @for (evento of eventosDoDia(); track evento.id) {
                          <li style="align-items: flex-start">
                            <i
                              class="sw2"
                              [class]="'sw2 ' + cor(evento.tipo)"
                              style="margin-top: 6px"
                            ></i>
                            <span style="flex: 1">
                              <b>{{ evento.titulo }}</b><br />
                              <small class="muted"
                                >{{ nomeDoTipoDeEvento(evento.tipo) }}
                                @if (evento.hora) {
                                  · {{ evento.hora }}
                                }
                                @if (evento.fim !== evento.inicio) {
                                  · até {{ dataCurta(evento.fim) }}
                                }
                              </small>
                            </span>
                            @if (podeGerir()) {
                              <button
                                class="btn sm ghost"
                                type="button"
                                (click)="removerEvento(evento)"
                              >
                                Remover
                              </button>
                            }
                          </li>
                        }
                      </ul>
                    } @else {
                      <p class="muted" style="margin: 0">Nenhum evento neste dia.</p>
                    }
                    @if (podeGerir()) {
                      <div style="margin-top: 12px" class="toolbar">
                        <button class="btn sm" type="button" (click)="abrirNovoEvento()">
                          <co-i nome="plus" tam="sm" />Evento neste dia
                        </button>
                        <button class="btn sm" type="button" (click)="abrirNovoDia()">
                          <co-i nome="cal" tam="sm" />Marcar feriado ou sábado letivo
                        </button>
                      </div>
                    }
                  </div>
                </section>

                <section class="panel" aria-labelledby="titulo-proximos">
                  <div class="panel-h">
                    <div><h2 id="titulo-proximos">Próximos eventos</h2></div>
                  </div>
                  <ul class="ev-list">
                    @if (proximos().length === 0) {
                      <li class="empty-list">Nenhum evento até o fim do ano letivo.</li>
                    }
                    @for (evento of proximos(); track evento.id) {
                      <li>
                        <button class="ev-item" type="button" (click)="irPara(evento.inicio)">
                          <span class="ev-date">
                            <b class="num">{{ numeroDoDia(evento.inicio) }}</b>
                            <small>{{ mesCurto(evento.inicio) }}</small>
                          </span>
                          <span>
                            <span class="tchip"
                              ><i class="sw2" [class]="'sw2 ' + cor(evento.tipo)"></i
                              >{{ nomeDoTipoDeEvento(evento.tipo) }}</span
                            >
                            <span class="t">{{ evento.titulo }}</span>
                            <span class="m"
                              >{{ evento.hora ?? '' }}
                              @if (evento.fim !== evento.inicio) {
                                até {{ dataCurta(evento.fim) }}
                              }
                            </span>
                          </span>
                        </button>
                      </li>
                    }
                  </ul>
                </section>
              </div>
            </div>

            <div class="info-strip">
              <co-i nome="info" tam="sm" />
              <span>
                A direção cadastra uma vez por ano o calendário aprovado pela SRE. Os dias letivos
                daqui entram na conta da frequência, no registro de faltas justificadas e na
                conferência das planilhas importadas.
              </span>
            </div>
          }
        </div>
      </div>
    </section>

    @if (novoEvento()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Novo evento no calendário</h2>
              <p>Aparece para toda a equipe.</p>
            </div>
            <button
              class="icon-btn"
              type="button"
              aria-label="Fechar"
              (click)="novoEvento.set(false)"
            >
              <co-i nome="x" />
            </button>
          </div>
          <form class="dlg-b" (ngSubmit)="salvarEvento()">
            <div class="field">
              <label for="ev-titulo">Título</label>
              <input
                id="ev-titulo"
                type="text"
                name="evTitulo"
                maxlength="120"
                [(ngModel)]="tituloDoEvento"
              />
            </div>
            <div class="row2">
              <div class="field">
                <label for="ev-data">Data</label>
                <input id="ev-data" type="date" name="evData" [(ngModel)]="dataDoEvento" />
              </div>
              <div class="field">
                <label for="ev-hora">Horário (opcional)</label>
                <input
                  id="ev-hora"
                  type="text"
                  name="evHora"
                  maxlength="40"
                  [(ngModel)]="horaDoEvento"
                />
              </div>
            </div>
            <div class="field">
              <label for="ev-tipo">Tipo</label>
              <select id="ev-tipo" name="evTipo" [(ngModel)]="tipoDoEvento">
                @for (t of tiposDeEvento; track t) {
                  <option [ngValue]="t">{{ nomeDoTipoDeEvento(t) }}</option>
                }
              </select>
            </div>
            <label class="check">
              <input type="checkbox" name="evAvisar" [(ngModel)]="avisarNoCanal" />
              <span>Avisar a equipe no canal Comunicados da direção</span>
            </label>
          </form>
          <div class="dlg-f">
            <button class="btn" type="button" (click)="novoEvento.set(false)">Cancelar</button>
            <button
              class="btn primary"
              type="button"
              [disabled]="!tituloDoEvento().trim() || !dataDoEvento() || salvando()"
              (click)="salvarEvento()"
            >
              Salvar no calendário
            </button>
          </div>
        </div>
      </dialog>
    }

    @if (novoDia()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Feriado, recesso ou sábado letivo</h2>
              <p>Sábado letivo soma um dia; os outros tipos descontam da conta do ano.</p>
            </div>
            <button class="icon-btn" type="button" aria-label="Fechar" (click)="novoDia.set(false)">
              <co-i nome="x" />
            </button>
          </div>
          <form class="dlg-b" (ngSubmit)="salvarDia()">
            <div class="field">
              <label for="dia-nome">O que é</label>
              <input
                id="dia-nome"
                type="text"
                name="diaNome"
                maxlength="120"
                [(ngModel)]="nomeDoDia"
              />
            </div>
            <div class="row2">
              <div class="field">
                <label for="dia-inicio">De</label>
                <input id="dia-inicio" type="date" name="diaInicio" [(ngModel)]="diaInicio" />
              </div>
              <div class="field">
                <label for="dia-fim">Até (opcional)</label>
                <input id="dia-fim" type="date" name="diaFim" [(ngModel)]="diaFim" />
              </div>
            </div>
            <div class="field">
              <label for="dia-tipo">Tipo</label>
              <select id="dia-tipo" name="diaTipo" [(ngModel)]="tipoDoDia">
                @for (t of tiposDeDia; track t) {
                  <option [ngValue]="t">{{ nomeDoTipoDeDia(t) }}</option>
                }
              </select>
            </div>
          </form>
          <div class="dlg-f">
            <button class="btn" type="button" (click)="novoDia.set(false)">Cancelar</button>
            <button
              class="btn primary"
              type="button"
              [disabled]="!nomeDoDia().trim() || !diaInicio() || salvando()"
              (click)="salvarDia()"
            >
              Marcar no calendário
            </button>
          </div>
        </div>
      </dialog>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
  `,
})
export class CalendarioPagina {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);

  protected readonly DIAS_DA_SEMANA = DIAS_DA_SEMANA;
  protected readonly MESES = MESES;
  protected readonly tiposDeDia: TipoDeDia[] = [
    'feriado',
    'recesso',
    'sem_aula',
    'ponto_facultativo',
    'sabado_letivo',
  ];
  protected readonly tiposDeEvento: TipoDeEvento[] = [
    'reuniao',
    'prazo',
    'avaliacao',
    'conselho_de_classe',
    'evento_da_escola',
    'outro',
  ];
  protected readonly anos = [2026, 2027, 2028];

  protected readonly ano = signal(new Date().getFullYear());
  protected readonly mes = signal(new Date().getMonth());
  protected readonly diaEscolhido = signal(this.hojeIso());
  protected readonly calendario = signal<ResumoDoCalendario | null>(null);
  protected readonly eventos = signal<EventoResumo[]>([]);
  protected readonly carregando = signal(true);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);

  protected readonly novoDia = signal(false);
  protected readonly nomeDoDia = signal('');
  protected readonly diaInicio = signal('');
  protected readonly diaFim = signal('');
  protected readonly tipoDoDia = signal<TipoDeDia>('feriado');

  protected readonly novoEvento = signal(false);
  protected readonly tituloDoEvento = signal('');
  protected readonly dataDoEvento = signal('');
  protected readonly horaDoEvento = signal('');
  protected readonly tipoDoEvento = signal<TipoDeEvento>('reuniao');
  protected readonly avisarNoCanal = signal(false);

  protected readonly podeGerir = computed(() => this.sessao.pode('calendario.gerir'));

  constructor() {
    void this.carregar();
  }

  private hojeIso(): string {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }

  /** As células do mês, com o estado de cada dia já resolvido. */
  protected readonly celulas = computed<Celula[]>(() => {
    const c = this.calendario();
    const ano = this.ano();
    const mes = this.mes();
    const saida: Celula[] = [];
    if (!c) {
      return saida;
    }
    const primeiro = new Date(ano, mes, 1);
    const quantos = new Date(ano, mes + 1, 0).getDate();
    const hoje = this.hojeIso();

    for (let i = 0; i < primeiro.getDay(); i++) {
      saida.push(this.celulaVazia(i));
    }
    for (let dia = 1; dia <= quantos; dia++) {
      const iso = `${ano}-${String(mes + 1).padStart(2, '0')}-${String(dia).padStart(2, '0')}`;
      const marcado = this.diaMarcado(iso);
      const semana = new Date(ano, mes, dia).getDay();
      const fimDeSemana = semana === 0 || semana === 6;
      const sabadoLetivo = !!marcado?.conta_como_letivo;
      const dentroDoAno = iso >= c.inicio && iso <= c.fim;
      const naoLetivo = marcado && !marcado.conta_como_letivo ? marcado : null;
      saida.push({
        iso,
        dia,
        vazia: false,
        letivo: dentroDoAno && !naoLetivo && (sabadoLetivo || !fimDeSemana),
        fimDeSemana,
        sabadoLetivo,
        tipoNaoLetivo: naoLetivo?.tipo ?? '',
        nomeNaoLetivo: naoLetivo?.nome ?? '',
        hoje: iso === hoje,
        eventos: this.eventosDe(iso),
      });
    }
    return saida;
  });

  private celulaVazia(i: number): Celula {
    return {
      iso: `vazia-${i}`,
      dia: 0,
      vazia: true,
      letivo: false,
      fimDeSemana: false,
      sabadoLetivo: false,
      tipoNaoLetivo: '',
      nomeNaoLetivo: '',
      hoje: false,
      eventos: [],
    };
  }

  private diaMarcado(iso: string): DiaNoResumo | null {
    return (
      (this.calendario()?.dias ?? []).find((d) => iso >= d.inicio && iso <= (d.fim || d.inicio)) ??
      null
    );
  }

  private eventosDe(iso: string): EventoResumo[] {
    return this.eventos().filter((e) => iso >= e.inicio && iso <= (e.fim || e.inicio));
  }

  protected readonly eventosDoDia = computed(() => this.eventosDe(this.diaEscolhido()));

  protected readonly proximos = computed(() => {
    const hoje = this.hojeIso();
    return this.eventos()
      .filter((e) => (e.fim || e.inicio) >= hoje)
      .sort((a, b) => a.inicio.localeCompare(b.inicio))
      .slice(0, 7);
  });

  protected readonly situacaoDoDia = computed(() => {
    const c = this.calendario();
    const iso = this.diaEscolhido();
    if (!c) {
      return '';
    }
    if (iso < c.inicio || iso > c.fim) {
      return 'Fora do ano letivo';
    }
    const marcado = this.diaMarcado(iso);
    if (marcado && !marcado.conta_como_letivo) {
      return `${this.nomeDoTipoDeDia(marcado.tipo)}: ${marcado.nome}`;
    }
    if (marcado?.conta_como_letivo) {
      return `Dia letivo · ${marcado.nome}`;
    }
    const semana = new Date(iso + 'T12:00:00').getDay();
    if (semana === 0 || semana === 6) {
      return 'Fim de semana, sem aula';
    }
    return 'Dia letivo';
  });

  protected progresso(dias: number): number {
    const total = this.calendario()?.dias_letivos ?? 0;
    return total ? Math.round((dias / total) * 100) : 0;
  }

  protected cor(tipo: TipoDeEvento): string {
    return COR_DO_EVENTO[tipo] ?? 'ev0';
  }

  protected dataCurta(iso: string): string {
    const [, m, d] = iso.split('-');
    return `${d}/${m}`;
  }

  protected numeroDoDia(iso: string): string {
    return String(Number(iso.split('-')[2]));
  }

  protected mesCurto(iso: string): string {
    return MESES[Number(iso.split('-')[1]) - 1].slice(0, 3);
  }

  protected rotuloLongo(iso: string): string {
    if (!iso || iso.startsWith('vazia')) {
      return '';
    }
    const [a, m, d] = iso.split('-').map(Number);
    const semana = SEMANA_LONGA[new Date(a, m - 1, d).getDay()];
    const texto = `${semana}, ${d} de ${MESES[m - 1]}`;
    return texto[0].toUpperCase() + texto.slice(1);
  }

  protected nomeDoTipoDeDia(tipo: string): string {
    return NOME_DO_TIPO_DE_DIA[tipo as TipoDeDia] ?? tipo;
  }

  protected nomeDoTipoDeEvento(tipo: string): string {
    return NOME_DO_TIPO_DE_EVENTO[tipo as TipoDeEvento] ?? tipo;
  }

  protected mudarMes(passo: number): void {
    this.mes.update((m) => Math.max(0, Math.min(11, m + passo)));
  }

  protected irPara(iso: string): void {
    this.mes.set(Number(iso.split('-')[1]) - 1);
    this.diaEscolhido.set(iso);
  }

  protected trocarAno(ano: number): void {
    this.ano.set(ano);
    void this.carregar();
  }

  protected async carregar(): Promise<void> {
    this.carregando.set(true);
    this.erro.set(null);
    try {
      this.calendario.set(
        await firstValueFrom(this.api.get<ResumoDoCalendario>(`/calendario/${this.ano()}`)),
      );
      this.eventos.set(
        await firstValueFrom(this.api.get<EventoResumo[]>(`/calendario/${this.ano()}/eventos`)),
      );
    } catch (erro) {
      this.calendario.set(null);
      this.eventos.set([]);
      if (erro instanceof ErroDeApi && erro.codigo !== 'sem_calendario') {
        this.erro.set(erro.message);
      }
    } finally {
      this.carregando.set(false);
    }
  }

  protected abrirNovoEvento(): void {
    this.dataDoEvento.set(this.diaEscolhido());
    this.novoEvento.set(true);
  }

  protected abrirNovoDia(): void {
    this.diaInicio.set(this.diaEscolhido());
    this.diaFim.set('');
    this.novoDia.set(true);
  }

  protected async salvarEvento(): Promise<void> {
    if (!this.tituloDoEvento().trim() || !this.dataDoEvento() || this.salvando()) {
      return;
    }
    this.salvando.set(true);
    try {
      await firstValueFrom(
        this.api.post(`/calendario/${this.ano()}/eventos`, {
          titulo: this.tituloDoEvento().trim(),
          inicio: this.dataDoEvento(),
          fim: this.dataDoEvento(),
          tipo: this.tipoDoEvento(),
          hora: this.horaDoEvento().trim() || null,
          publico: 'equipe',
          avisar: this.avisarNoCanal(),
        }),
      );
      this.novoEvento.set(false);
      this.tituloDoEvento.set('');
      this.horaDoEvento.set('');
      await this.carregar();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui salvar o evento.');
    } finally {
      this.salvando.set(false);
    }
  }

  protected async removerEvento(evento: EventoResumo): Promise<void> {
    try {
      await firstValueFrom(this.api.delete(`/calendario/${this.ano()}/eventos/${evento.id}`));
      await this.carregar();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui remover o evento.');
    }
  }

  protected async salvarDia(): Promise<void> {
    if (!this.nomeDoDia().trim() || !this.diaInicio() || this.salvando()) {
      return;
    }
    this.salvando.set(true);
    try {
      await firstValueFrom(
        this.api.post(`/calendario/${this.ano()}/dias`, {
          nome: this.nomeDoDia().trim(),
          inicio: this.diaInicio(),
          fim: this.diaFim() || this.diaInicio(),
          tipo: this.tipoDoDia(),
        }),
      );
      this.novoDia.set(false);
      this.nomeDoDia.set('');
      await this.carregar();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui marcar o dia.');
    } finally {
      this.salvando.set(false);
    }
  }
}
