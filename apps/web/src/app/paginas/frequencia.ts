import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { desdeQuando, porcentagem } from '../nucleo/formato';
import {
  AlunoNaFrequencia,
  NOME_CURTO_DO_ALERTA,
  NOME_DA_FAIXA,
  ResumoDaFrequencia,
  TipoAlerta,
  Turma,
} from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

const FAIXAS: string[] = ['abaixo_de_50', 'entre_50_e_75', 'entre_75_e_90', 'acima_de_90'];

@Component({
  selector: 'co-frequencia',
  imports: [FormsModule, RouterLink],
  template: `
    <header class="topo">
      <h1>Frequência</h1>
      @if (podeImportar()) {
        <a class="botao" routerLink="/frequencia/importar">Importar planilha</a>
      }
    </header>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }

    @let dados = resumo();
    @if (carregando()) {
      <p class="vazio">Carregando…</p>
    } @else if (dados && dados.com_dados === 0) {
      <section class="cartao vazio-inicial">
        <h2>Nenhuma planilha importada ainda</h2>
        <p>
          A frequência vem das planilhas que a escola exporta do SIMADE ou do DED+. Importe o
          relatório da turma ou a lista de busca ativa para ver os gráficos e os alertas.
        </p>
        @if (podeImportar()) {
          <a class="botao" routerLink="/frequencia/importar">Importar a primeira planilha</a>
        }
      </section>
    } @else if (dados) {
      <section class="indicadores">
        <article class="indicador destaque">
          <p class="numero">{{ media() }}</p>
          <p class="rotulo">Frequência média</p>
        </article>
        <article class="indicador" [class.alerta]="dados.abaixo_de_75 > 0">
          <p class="numero">{{ dados.abaixo_de_75 }}</p>
          <p class="rotulo">Abaixo de 75%</p>
        </article>
        <article class="indicador" [class.alerta]="dados.conselho_tutelar > 0">
          <p class="numero">{{ dados.conselho_tutelar }}</p>
          <p class="rotulo">Conselho Tutelar</p>
        </article>
        <article class="indicador" [class.atencao]="dados.busca_ativa > 0">
          <p class="numero">{{ dados.busca_ativa }}</p>
          <p class="rotulo">Busca ativa</p>
        </article>
        <article class="indicador" [class.atencao]="dados.pe_de_meia_em_risco > 0">
          <p class="numero">{{ dados.pe_de_meia_em_risco }}</p>
          <p class="rotulo">Pé-de-Meia em risco</p>
        </article>
        <article class="indicador">
          <p class="numero">{{ dados.faltas_justificadas }}</p>
          <p class="rotulo">Faltas justificadas</p>
        </article>
      </section>

      @if (dados.ultima_importacao) {
        <p class="procedencia">
          Última importação: {{ dados.ultima_importacao.arquivo }},
          {{ quando(dados.ultima_importacao.aplicada_em) }}
          @if (dados.ultima_importacao.por) {
            , por {{ dados.ultima_importacao.por }}
          }
        </p>
      }

      @if (podeConselho() && dados.conselho_tutelar > 0) {
        <a class="botao secundario largo" routerLink="/conselho-tutelar">
          Ver a relação do Conselho Tutelar ({{ dados.conselho_tutelar }})
        </a>
      }

      <h2 class="titulo-da-secao">Situação de cada turma</h2>
      <ul class="turmas">
        @for (turma of dados.turmas; track turma.turma_id) {
          <li class="cartao">
            <div class="cabecalho-da-turma">
              <strong>{{ turma.nome }}</strong>
              <span class="ajuda">{{ turma.alunos }} alunos</span>
            </div>
            <div
              class="barra"
              role="img"
              [attr.aria-label]="descreverTurma(turma.nome, turma.faixas)"
            >
              @for (faixa of faixas; track faixa) {
                @if ((turma.faixas[faixa] ?? 0) > 0) {
                  <span
                    class="pedaco"
                    [class]="'pedaco ' + faixa"
                    [style.flex-grow]="turma.faixas[faixa]"
                    [title]="nomeDaFaixa(faixa) + ': ' + turma.faixas[faixa]"
                  >
                    {{ turma.faixas[faixa] }}
                  </span>
                }
              }
            </div>
          </li>
        }
      </ul>

      <div class="legenda">
        @for (faixa of faixas; track faixa) {
          <span class="item"><i [class]="'marca ' + faixa"></i>{{ nomeDaFaixa(faixa) }}</span>
        }
      </div>
    }

    <h2 class="titulo-da-secao">Alunos</h2>
    <div class="filtros">
      <input
        type="search"
        name="busca"
        [(ngModel)]="busca"
        (ngModelChange)="recarregarComAtraso()"
        placeholder="Buscar por nome ou matrícula"
        aria-label="Buscar aluno"
      />
      <select
        name="turma"
        [(ngModel)]="turmaEscolhida"
        (ngModelChange)="carregarAlunos()"
        aria-label="Turma"
      >
        <option [ngValue]="null">Todas as turmas</option>
        @for (turma of turmas(); track turma.id) {
          <option [ngValue]="turma.id">{{ turma.nome_exibicao }}</option>
        }
      </select>
      <select
        name="alerta"
        [(ngModel)]="alertaEscolhido"
        (ngModelChange)="carregarAlunos()"
        aria-label="Alerta"
      >
        <option [ngValue]="null">Todos os alunos</option>
        <option value="__com_alerta">Só quem tem alerta</option>
        <option value="reprovacao_por_falta">Risco de reprovação</option>
        <option value="conselho_tutelar">Conselho Tutelar</option>
        <option value="busca_ativa">Busca ativa</option>
        <option value="pe_de_meia">Pé-de-Meia</option>
        <option value="media">Média baixa</option>
      </select>
    </div>

    @if (alunos().length === 0) {
      <p class="vazio">Nenhum aluno com esses filtros.</p>
    } @else {
      <ul class="lista">
        @for (item of alunos(); track item.aluno.id) {
          <li>
            <a class="aluno" [routerLink]="['/alunos', item.aluno.id]">
              <span class="percentual" [class]="'percentual ' + item.faixa">
                {{ percentual(item) }}
              </span>
              <span class="meio">
                <strong>{{ item.aluno.nome }}</strong>
                <span class="ajuda">
                  {{ item.aluno.turma?.nome_exibicao ?? 'sem turma' }}
                  @if (item.retrato?.faltas !== null && item.retrato) {
                    · {{ item.retrato.faltas }} faltas
                  }
                </span>
                @if (item.alertas.length) {
                  <span class="etiquetas">
                    @for (alerta of item.alertas; track alerta.tipo) {
                      <span class="etiqueta" [class.alerta]="alerta.severidade === 'grave'">
                        {{ nomeDoAlerta(alerta.tipo) }}
                      </span>
                    }
                  </span>
                }
              </span>
            </a>
          </li>
        }
      </ul>
    }
  `,
  styles: `
    .topo {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      flex-wrap: wrap;
    }

    .vazio-inicial {
      text-align: center;
    }

    .indicadores {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
      gap: 0.6rem;
      margin-bottom: 0.75rem;
    }

    .indicador {
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      padding: 0.7rem 0.8rem;
      text-align: center;
    }

    .indicador.destaque {
      background: var(--primaria);
      color: var(--primaria-contraste);
      border-color: transparent;
    }

    .indicador.alerta {
      border-color: var(--alerta);
    }

    .indicador.atencao {
      border-color: var(--atencao);
    }

    .numero {
      margin: 0;
      font-size: 1.6rem;
      font-weight: 700;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }

    .rotulo {
      margin: 0.15rem 0 0;
      font-size: 0.75rem;
      color: var(--texto-suave);
    }

    .indicador.destaque .rotulo {
      color: color-mix(in srgb, var(--primaria-contraste) 80%, transparent);
    }

    .procedencia {
      font-size: 0.78rem;
      color: var(--texto-suave);
      margin-bottom: 0.75rem;
    }

    .largo {
      display: block;
      text-align: center;
      margin-bottom: 0.5rem;
    }

    .titulo-da-secao {
      margin: 1.5rem 0 0.75rem;
    }

    .turmas {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.6rem;
    }

    .cabecalho-da-turma {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.5rem;
      margin-bottom: 0.4rem;
    }

    .barra {
      display: flex;
      height: 26px;
      border-radius: 6px;
      overflow: hidden;
      background: var(--fundo-suave);
    }

    .pedaco {
      display: grid;
      place-items: center;
      min-width: 24px;
      color: #fff;
      font-size: 0.72rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }

    .pedaco.abaixo_de_50,
    .marca.abaixo_de_50 {
      background: var(--faixa-critica);
    }
    .pedaco.entre_50_e_75,
    .marca.entre_50_e_75 {
      background: var(--faixa-baixa);
    }
    .pedaco.entre_75_e_90,
    .marca.entre_75_e_90 {
      background: var(--faixa-atencao);
    }
    .pedaco.acima_de_90,
    .marca.acima_de_90 {
      background: var(--faixa-boa);
    }

    .legenda {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-top: 0.6rem;
      font-size: 0.75rem;
      color: var(--texto-suave);
    }

    .legenda .item {
      display: flex;
      align-items: center;
      gap: 0.3rem;
    }

    .marca {
      width: 11px;
      height: 11px;
      border-radius: 3px;
      display: inline-block;
    }

    .filtros {
      display: grid;
      grid-template-columns: 1fr;
      gap: 0.5rem;
      margin-bottom: 0.75rem;
    }

    @media (min-width: 560px) {
      .filtros {
        grid-template-columns: 2fr 1fr 1fr;
      }
    }

    .aluno {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      padding: 0.6rem 0.8rem;
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      text-decoration: none;
      color: var(--texto);
    }

    .percentual {
      display: grid;
      place-items: center;
      width: 56px;
      height: 44px;
      flex: none;
      border-radius: 10px;
      background: var(--fundo-suave);
      color: #fff;
      font-weight: 700;
      font-size: 0.85rem;
      font-variant-numeric: tabular-nums;
    }

    .percentual.sem_dados {
      background: var(--faixa-sem-dados);
    }
    .percentual.abaixo_de_50 {
      background: var(--faixa-critica);
    }
    .percentual.entre_50_e_75 {
      background: var(--faixa-baixa);
    }
    .percentual.entre_75_e_90 {
      background: var(--faixa-atencao);
    }
    .percentual.acima_de_90 {
      background: var(--faixa-boa);
    }

    .meio {
      display: grid;
      gap: 0.1rem;
      min-width: 0;
    }

    .etiquetas {
      display: flex;
      flex-wrap: wrap;
      gap: 0.25rem;
      margin-top: 0.2rem;
    }
  `,
})
export class Frequencia {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);

  protected readonly faixas = FAIXAS;
  protected readonly resumo = signal<ResumoDaFrequencia | null>(null);
  protected readonly alunos = signal<AlunoNaFrequencia[]>([]);
  protected readonly turmas = signal<Turma[]>([]);
  protected readonly carregando = signal(true);
  protected readonly erro = signal<string | null>(null);

  protected readonly busca = signal('');
  protected readonly turmaEscolhida = signal<number | null>(null);
  protected readonly alertaEscolhido = signal<string | null>(null);

  protected readonly podeImportar = computed(() => this.sessao.pode('planilhas.importar'));
  protected readonly podeConselho = computed(() => this.sessao.pode('conselho_tutelar.copiar'));
  protected readonly media = computed(() => porcentagem(this.resumo()?.frequencia_media ?? null));

  private atraso?: ReturnType<typeof setTimeout>;

  constructor() {
    void this.carregar();
  }

  private async carregar(): Promise<void> {
    this.carregando.set(true);
    try {
      const [resumo, turmas] = await Promise.all([
        firstValueFrom(this.api.get<ResumoDaFrequencia>('/frequencia/resumo')),
        firstValueFrom(this.api.get<Turma[]>('/turmas')),
      ]);
      this.resumo.set(resumo);
      this.turmas.set(turmas);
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
    return valor === null ? '—' : porcentagem(valor, 0);
  }

  protected nomeDoAlerta(tipo: TipoAlerta): string {
    return NOME_CURTO_DO_ALERTA[tipo] ?? tipo;
  }

  protected nomeDaFaixa(faixa: string): string {
    return NOME_DA_FAIXA[faixa] ?? faixa;
  }

  protected quando(iso: string | null): string {
    return iso ? desdeQuando(iso) : '—';
  }

  /** O gráfico é uma barra; quem usa leitor de tela recebe a mesma informação em texto. */
  protected descreverTurma(nome: string, faixas: Record<string, number>): string {
    const partes = FAIXAS.filter((faixa) => (faixas[faixa] ?? 0) > 0).map(
      (faixa) => `${faixas[faixa]} ${this.nomeDaFaixa(faixa).toLowerCase()}`,
    );
    return `${nome}: ${partes.join(', ')}.`;
  }
}
