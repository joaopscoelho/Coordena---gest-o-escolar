import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { dataCurta } from '../nucleo/formato';
import {
  EventoResumo,
  NOME_DO_TIPO_DE_DIA,
  NOME_DO_TIPO_DE_EVENTO,
  ResumoDoCalendario,
  TipoDeDia,
  TipoDeEvento,
} from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

const TIPOS_DE_DIA: TipoDeDia[] = [
  'feriado',
  'recesso',
  'sem_aula',
  'ponto_facultativo',
  'sabado_letivo',
];

const TIPOS_DE_EVENTO: TipoDeEvento[] = [
  'reuniao',
  'prazo',
  'avaliacao',
  'conselho_de_classe',
  'evento_da_escola',
  'outro',
];

@Component({
  selector: 'co-calendario',
  imports: [FormsModule],
  template: `
    <header class="topo">
      <h1>Calendário letivo</h1>
      <select name="ano" [(ngModel)]="ano" (ngModelChange)="carregar()" aria-label="Ano">
        @for (opcao of anos; track opcao) {
          <option [ngValue]="opcao">{{ opcao }}</option>
        }
      </select>
    </header>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }

    @let dados = calendario();
    @if (carregando()) {
      <p class="vazio">Carregando…</p>
    } @else if (!dados) {
      <section class="cartao">
        <h2>O ano de {{ ano() }} ainda não está cadastrado</h2>
        <p class="ajuda">
          O calendário é o que permite contar dias letivos — para o mínimo de 200 do ano (LDB, art.
          24, I) e para saber quantos dias uma falta justificada cobre.
        </p>
        @if (podeGerir()) {
          <form (ngSubmit)="criar()">
            <div class="duas">
              <div class="campo">
                <label for="inicio">Início das aulas</label>
                <input id="inicio" name="inicio" type="date" [(ngModel)]="inicio" />
              </div>
              <div class="campo">
                <label for="fim">Fim das aulas</label>
                <input id="fim" name="fim" type="date" [(ngModel)]="fim" />
              </div>
            </div>
            <label class="opcao">
              <input type="checkbox" name="trimestres" [(ngModel)]="comTrimestres" />
              <span>Criar os três trimestres automaticamente</span>
            </label>
            <button type="submit" [disabled]="!inicio() || !fim() || salvando()">
              Cadastrar {{ ano() }}
            </button>
          </form>
        }
      </section>
    } @else {
      <section class="indicadores">
        <article class="indicador destaque">
          <p class="numero">{{ dados.dias_letivos }}</p>
          <p class="rotulo">Dias letivos no ano</p>
        </article>
        <article class="indicador">
          <p class="numero">{{ dados.ate_hoje }}</p>
          <p class="rotulo">Até hoje</p>
        </article>
        <article class="indicador">
          <p class="numero">{{ dados.restantes }}</p>
          <p class="rotulo">Restantes</p>
        </article>
      </section>

      @if (!dados.fecha_o_minimo) {
        <p class="aviso erro">
          O ano está com {{ dados.dias_letivos }} dias letivos. Faltam
          {{ dados.faltam_para_o_minimo }} para os 200 exigidos pela LDB (art. 24, I).
        </p>
      } @else {
        <p class="aviso sucesso">O ano fecha os 200 dias letivos exigidos pela LDB (art. 24, I).</p>
      }

      <p class="ajuda">De {{ data(dados.inicio) }} a {{ data(dados.fim) }}.</p>

      @if (dados.periodos.length) {
        <h2 class="titulo-da-secao">Trimestres</h2>
        <ul class="lista">
          @for (periodo of dados.periodos; track periodo.id) {
            <li class="cartao linha">
              <div>
                <strong>{{ periodo.nome }}</strong>
                <p class="ajuda">{{ data(periodo.inicio) }} a {{ data(periodo.fim) }}</p>
              </div>
              <span class="etiqueta">{{ periodo.dias_letivos }} dias</span>
            </li>
          }
        </ul>
      }

      <h2 class="titulo-da-secao">Feriados, recessos e sábados letivos</h2>
      @if (podeGerir()) {
        <form class="cartao" (ngSubmit)="marcarDia()">
          <div class="campo">
            <label for="nome-do-dia">O que é</label>
            <input
              id="nome-do-dia"
              name="nomeDoDia"
              [(ngModel)]="nomeDoDia"
              placeholder="Recesso de julho"
            />
          </div>
          <div class="duas">
            <div class="campo">
              <label for="dia-inicio">De</label>
              <input id="dia-inicio" name="diaInicio" type="date" [(ngModel)]="diaInicio" />
            </div>
            <div class="campo">
              <label for="dia-fim">Até</label>
              <input id="dia-fim" name="diaFim" type="date" [(ngModel)]="diaFim" />
            </div>
          </div>
          <div class="campo">
            <label for="tipo-do-dia">Tipo</label>
            <select id="tipo-do-dia" name="tipoDoDia" [(ngModel)]="tipoDoDia">
              @for (tipo of tiposDeDia; track tipo) {
                <option [value]="tipo">{{ nomeDoTipoDeDia(tipo) }}</option>
              }
            </select>
            <p class="ajuda">Sábado letivo soma um dia; os outros tipos descontam.</p>
          </div>
          <button type="submit" [disabled]="!nomeDoDia().trim() || !diaInicio()">Marcar</button>
        </form>
      }

      @if (dados.dias.length === 0) {
        <p class="vazio">Nenhum dia marcado ainda.</p>
      } @else {
        <ul class="lista">
          @for (dia of dados.dias; track dia.id) {
            <li class="cartao linha" [class.letivo]="dia.conta_como_letivo">
              <div>
                <strong>{{ dia.nome }}</strong>
                <p class="ajuda">
                  {{ data(dia.inicio) }}
                  @if (dia.fim !== dia.inicio) {
                    a {{ data(dia.fim) }}
                  }
                  · {{ nomeDoTipoDeDia(dia.tipo) }}
                </p>
              </div>
              @if (podeGerir()) {
                <button type="button" class="discreto" (click)="apagarDia(dia.id)">remover</button>
              }
            </li>
          }
        </ul>
      }

      <h2 class="titulo-da-secao">Eventos</h2>
      @if (podeGerir()) {
        <details class="cartao">
          <summary>Novo evento</summary>
          <form (ngSubmit)="criarEvento()">
            <div class="campo">
              <label for="titulo-do-evento">Título</label>
              <input id="titulo-do-evento" name="tituloDoEvento" [(ngModel)]="tituloDoEvento" />
            </div>
            <div class="duas">
              <div class="campo">
                <label for="data-do-evento">Data</label>
                <input
                  id="data-do-evento"
                  name="dataDoEvento"
                  type="date"
                  [(ngModel)]="dataDoEvento"
                />
              </div>
              <div class="campo">
                <label for="hora-do-evento">Hora</label>
                <input
                  id="hora-do-evento"
                  name="horaDoEvento"
                  type="time"
                  [(ngModel)]="horaDoEvento"
                />
              </div>
            </div>
            <div class="campo">
              <label for="tipo-do-evento">Tipo</label>
              <select id="tipo-do-evento" name="tipoDoEvento" [(ngModel)]="tipoDoEvento">
                @for (tipo of tiposDeEvento; track tipo) {
                  <option [value]="tipo">{{ nomeDoTipoDeEvento(tipo) }}</option>
                }
              </select>
            </div>
            <label class="opcao">
              <input type="checkbox" name="avisar" [(ngModel)]="avisarNoCanal" />
              <span>Publicar também no canal de comunicados</span>
            </label>
            <button type="submit" [disabled]="!tituloDoEvento().trim() || !dataDoEvento()">
              Criar evento
            </button>
          </form>
        </details>
      }

      @if (eventos().length === 0) {
        <p class="vazio">Nenhum evento no calendário.</p>
      } @else {
        <ul class="lista">
          @for (evento of eventos(); track evento.id) {
            <li class="cartao linha">
              <div>
                <strong>{{ evento.titulo }}</strong>
                <p class="ajuda">
                  {{ data(evento.inicio) }}
                  @if (evento.hora) {
                    às {{ evento.hora.slice(0, 5) }}
                  }
                  · {{ nomeDoTipoDeEvento(evento.tipo) }}
                </p>
              </div>
              @if (podeGerir()) {
                <button type="button" class="discreto" (click)="apagarEvento(evento.id)">
                  remover
                </button>
              }
            </li>
          }
        </ul>
      }
    }
  `,
  styles: `
    .topo {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      margin-bottom: 0.75rem;
    }

    .topo select {
      width: auto;
      min-width: 100px;
    }

    .indicadores {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 0.6rem;
      margin-bottom: 0.75rem;
    }

    .indicador {
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      padding: 0.7rem;
      text-align: center;
    }

    .indicador.destaque {
      background: var(--primaria);
      color: var(--primaria-contraste);
      border-color: transparent;
    }

    .numero {
      margin: 0;
      font-size: 1.6rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }

    .rotulo {
      margin: 0.15rem 0 0;
      font-size: 0.72rem;
      color: var(--texto-suave);
    }

    .indicador.destaque .rotulo {
      color: color-mix(in srgb, var(--primaria-contraste) 80%, transparent);
    }

    .titulo-da-secao {
      margin: 1.5rem 0 0.75rem;
    }

    .linha {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
    }

    .linha p {
      margin: 0;
    }

    .linha.letivo {
      border-left: 4px solid var(--sucesso);
    }

    .duas {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.6rem;
    }

    .opcao {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      margin-bottom: 0.75rem;
      font-weight: 500;
      color: var(--texto);
    }

    .opcao input {
      width: auto;
      min-height: auto;
      accent-color: var(--primaria);
    }

    details summary {
      cursor: pointer;
      font-weight: 600;
    }

    details form {
      margin-top: 1rem;
    }
  `,
})
export class CalendarioPagina {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);

  protected readonly tiposDeDia = TIPOS_DE_DIA;
  protected readonly tiposDeEvento = TIPOS_DE_EVENTO;
  protected readonly anos = [2026, 2027, 2028];

  protected readonly ano = signal(new Date().getFullYear());
  protected readonly calendario = signal<ResumoDoCalendario | null>(null);
  protected readonly eventos = signal<EventoResumo[]>([]);
  protected readonly carregando = signal(true);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);

  protected readonly inicio = signal('');
  protected readonly fim = signal('');
  protected readonly comTrimestres = signal(true);

  protected readonly nomeDoDia = signal('');
  protected readonly diaInicio = signal('');
  protected readonly diaFim = signal('');
  protected readonly tipoDoDia = signal<TipoDeDia>('feriado');

  protected readonly tituloDoEvento = signal('');
  protected readonly dataDoEvento = signal('');
  protected readonly horaDoEvento = signal('');
  protected readonly tipoDoEvento = signal<TipoDeEvento>('reuniao');
  protected readonly avisarNoCanal = signal(false);

  protected readonly podeGerir = computed(() => this.sessao.pode('calendario.gerir'));

  constructor() {
    this.inicio.set(`${this.ano()}-02-04`);
    this.fim.set(`${this.ano()}-12-18`);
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

  protected data(iso: string): string {
    return dataCurta(iso);
  }

  protected nomeDoTipoDeDia(tipo: string): string {
    return NOME_DO_TIPO_DE_DIA[tipo as TipoDeDia] ?? tipo;
  }

  protected nomeDoTipoDeEvento(tipo: string): string {
    return NOME_DO_TIPO_DE_EVENTO[tipo as TipoDeEvento] ?? tipo;
  }

  private trimestres(): { nome: string; inicio: string; fim: string }[] {
    if (!this.comTrimestres()) {
      return [];
    }
    const ano = this.ano();
    return [
      { nome: '1º trimestre', inicio: this.inicio(), fim: `${ano}-05-15` },
      { nome: '2º trimestre', inicio: `${ano}-05-18`, fim: `${ano}-09-04` },
      { nome: '3º trimestre', inicio: `${ano}-09-08`, fim: this.fim() },
    ];
  }

  protected async criar(): Promise<void> {
    this.salvando.set(true);
    this.erro.set(null);
    try {
      this.calendario.set(
        await firstValueFrom(
          this.api.post<ResumoDoCalendario>('/calendario', {
            ano: this.ano(),
            inicio: this.inicio(),
            fim: this.fim(),
            periodos: this.trimestres(),
          }),
        ),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui cadastrar.');
    } finally {
      this.salvando.set(false);
    }
  }

  protected async marcarDia(): Promise<void> {
    this.erro.set(null);
    try {
      this.calendario.set(
        await firstValueFrom(
          this.api.post<ResumoDoCalendario>(`/calendario/${this.ano()}/dias`, {
            inicio: this.diaInicio(),
            fim: this.diaFim() || this.diaInicio(),
            nome: this.nomeDoDia().trim(),
            tipo: this.tipoDoDia(),
          }),
        ),
      );
      this.nomeDoDia.set('');
      this.diaInicio.set('');
      this.diaFim.set('');
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui marcar o dia.');
    }
  }

  protected async apagarDia(id: number): Promise<void> {
    await firstValueFrom(this.api.delete(`/calendario/${this.ano()}/dias/${id}`));
    await this.carregar();
  }

  protected async criarEvento(): Promise<void> {
    this.erro.set(null);
    try {
      await firstValueFrom(
        this.api.post<EventoResumo>(`/calendario/${this.ano()}/eventos`, {
          titulo: this.tituloDoEvento().trim(),
          tipo: this.tipoDoEvento(),
          inicio: this.dataDoEvento(),
          hora: this.horaDoEvento() || null,
          avisar_no_canal: this.avisarNoCanal(),
        }),
      );
      this.tituloDoEvento.set('');
      this.dataDoEvento.set('');
      this.horaDoEvento.set('');
      this.avisarNoCanal.set(false);
      await this.carregar();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui criar o evento.');
    }
  }

  protected async apagarEvento(id: number): Promise<void> {
    await firstValueFrom(this.api.delete(`/calendario/${this.ano()}/eventos/${id}`));
    await this.carregar();
  }
}
