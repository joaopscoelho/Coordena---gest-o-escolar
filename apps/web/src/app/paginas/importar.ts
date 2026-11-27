import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { desdeQuando } from '../nucleo/formato';
import {
  ImportacaoNaLista,
  NOME_DA_FAIXA,
  PreviaDaImportacao,
  TipoImportacao,
} from '../nucleo/modelos';

@Component({
  selector: 'co-importar',
  imports: [FormsModule, RouterLink],
  template: `
    <header class="topo">
      <a routerLink="/frequencia" class="voltar" aria-label="Voltar">‹</a>
      <h1>Importar planilha</h1>
    </header>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }
    @if (sucesso()) {
      <p class="aviso sucesso" role="status">{{ sucesso() }}</p>
    }

    @if (!previa()) {
      <section class="cartao">
        <p class="ajuda">
          Exporte do SIMADE, do DED+ ou do Google Planilhas e envie aqui. Aceita .xlsx, .xlsm, .xls
          e .csv, com várias abas e com linhas de título antes do cabeçalho.
        </p>

        <fieldset class="tipos">
          <legend>O que é esta planilha?</legend>
          <label>
            <input type="radio" name="tipo" value="completo" [(ngModel)]="tipo" />
            <span>
              <strong>Relatório completo da turma</strong>
              <small>Todos os alunos. Alimenta médias, gráficos e alertas.</small>
            </span>
          </label>
          <label>
            <input type="radio" name="tipo" value="busca_ativa" [(ngModel)]="tipo" />
            <span>
              <strong>Lista de busca ativa</strong>
              <small>Só alunos em alerta, período curto. Não mexe nas médias da turma.</small>
            </span>
          </label>
        </fieldset>

        <label class="area-de-envio">
          <input type="file" (change)="escolher($event)" accept=".xlsx,.xlsm,.xls,.csv" />
          <span>{{ arquivo() ? arquivo()!.name : 'Escolher arquivo' }}</span>
        </label>

        <button type="button" (click)="conferir()" [disabled]="!arquivo() || conferindo()">
          {{ conferindo() ? 'Conferindo…' : 'Conferir antes de aplicar' }}
        </button>
      </section>

      @if (historico().length) {
        <h2 class="titulo-da-secao">Importações anteriores</h2>
        <ul class="lista">
          @for (item of historico(); track item.id) {
            <li class="cartao historico">
              <div>
                <strong>{{ item.arquivo_nome }}</strong>
                <p class="ajuda">
                  {{ item.situacao }} · {{ item.linhas }} linhas ·
                  {{ quando(item.aplicada_em ?? item.criado_em) }}
                  @if (item.criado_por) {
                    · {{ item.criado_por.nome }}
                  }
                </p>
              </div>
              @if (item.situacao === 'aplicada' && item.id === ultimaAplicada()) {
                <button type="button" class="perigo" (click)="desfazer(item)">Desfazer</button>
              }
            </li>
          }
        </ul>
      }
    } @else {
      @let p = previa()!;
      <section class="cartao">
        <h2>Confira antes de aplicar</h2>
        <p class="ajuda">{{ p.arquivo_nome }} · abas: {{ p.abas.join(', ') }}</p>

        @if (p.aviso_de_dias_letivos) {
          <p class="aviso atencao">{{ p.aviso_de_dias_letivos }}</p>
        }

        <div class="numeros">
          <span
            ><strong>{{ p.linhas_validas }}</strong> linhas boas</span
          >
          <span [class.ruim]="p.erros.length > 0">
            <strong>{{ p.erros.length }}</strong> com erro
          </span>
          <span
            ><strong>{{ p.alunos_novos.length }}</strong> alunos novos</span
          >
          <span
            ><strong>{{ p.alunos_conhecidos }}</strong> já cadastrados</span
          >
        </div>

        @if (p.turmas_novas.length) {
          <p class="ajuda">Turmas que serão criadas: {{ p.turmas_novas.join(', ') }}</p>
        }

        @if (Object.keys(p.faixas).length) {
          <h3>Como a frequência vai ficar</h3>
          <ul class="faixas">
            @for (faixa of faixasOrdenadas(p.faixas); track faixa[0]) {
              <li>
                <span class="barra-faixa" [class]="'barra-faixa ' + faixa[0]"></span>
                {{ nomeDaFaixa(faixa[0]) }}: <strong>{{ faixa[1] }}</strong>
              </li>
            }
          </ul>
        }

        @if (p.alertas_que_surgem.length || p.alertas_que_somem.length) {
          <h3>Alertas</h3>
          <p class="ajuda">
            Vão surgir: <strong>{{ p.alertas_que_surgem.length }}</strong> · Vão deixar de existir:
            <strong>{{ p.alertas_que_somem.length }}</strong>
          </p>
          <ul class="mudancas">
            @for (item of p.alertas_que_surgem.slice(0, 8); track $index) {
              <li class="surge">+ {{ item.aluno }} — {{ item.tipo }}</li>
            }
            @for (item of p.alertas_que_somem.slice(0, 8); track $index) {
              <li class="some">− {{ item.aluno }} — {{ item.tipo }}</li>
            }
          </ul>
        }

        @if (p.erros.length) {
          <h3>Linhas com problema</h3>
          <ul class="erros">
            @for (linha of p.erros.slice(0, 10); track $index) {
              <li>
                Linha {{ linha.numero }} ({{ linha.aba }})
                @if (linha.coluna) {
                  , coluna {{ linha.coluna }}
                }
                : {{ linha.mensagem }}
              </li>
            }
          </ul>
          <p class="ajuda">Essas linhas ficam de fora; o resto é importado normalmente.</p>
        }

        <details class="mapeamento">
          <summary>Colunas reconhecidas ({{ Object.keys(p.mapa).length }})</summary>
          <p class="ajuda">Se o sistema errou alguma, corrija aqui e confira de novo.</p>
          @for (campo of p.campos; track campo.chave) {
            <div class="campo-do-mapa">
              <label [attr.for]="'mapa-' + campo.chave">
                {{ campo.rotulo }}
                @if (obrigatorio(campo, p.tipo)) {
                  <span class="obrigatorio">obrigatória</span>
                }
              </label>
              <select
                [attr.id]="'mapa-' + campo.chave"
                [ngModel]="mapa()[campo.chave] ?? ''"
                (ngModelChange)="mudarColuna(campo.chave, $event)"
                [name]="'mapa-' + campo.chave"
              >
                <option value="">— não tem —</option>
                @for (coluna of p.cabecalho; track coluna) {
                  <option [value]="coluna">{{ coluna }}</option>
                }
              </select>
            </div>
          }
          <button type="button" class="secundario" (click)="conferir()">
            Conferir de novo com estas colunas
          </button>
        </details>

        <div class="acoes">
          <button
            type="button"
            (click)="aplicar()"
            [disabled]="aplicando() || p.linhas_validas === 0"
          >
            {{ aplicando() ? 'Aplicando…' : 'Aplicar ' + p.linhas_validas + ' linhas' }}
          </button>
          <button type="button" class="secundario" (click)="cancelar()">Cancelar</button>
        </div>
      </section>
    }
  `,
  styles: `
    .topo {
      display: flex;
      align-items: center;
      gap: 0.3rem;
      margin-bottom: 0.75rem;
    }

    .voltar {
      font-size: 1.6rem;
      line-height: 1;
      text-decoration: none;
      color: var(--texto);
    }

    h1 {
      font-size: 1.3rem;
      margin: 0;
    }

    h3 {
      margin: 1rem 0 0.4rem;
    }

    fieldset.tipos {
      border: 0;
      padding: 0;
      margin: 0 0 1rem;
    }

    fieldset.tipos legend {
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--texto-suave);
      margin-bottom: 0.4rem;
      padding: 0;
    }

    fieldset.tipos label {
      display: flex;
      gap: 0.6rem;
      align-items: flex-start;
      padding: 0.6rem;
      margin-bottom: 0.4rem;
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      color: var(--texto);
      font-weight: 400;
      cursor: pointer;
    }

    fieldset.tipos input {
      width: auto;
      min-height: auto;
      margin-top: 0.25rem;
      accent-color: var(--primaria);
    }

    fieldset.tipos small {
      display: block;
      color: var(--texto-suave);
      font-size: 0.8rem;
    }

    .area-de-envio {
      display: grid;
      place-items: center;
      padding: 1.5rem 1rem;
      margin-bottom: 1rem;
      border: 2px dashed var(--borda);
      border-radius: var(--raio);
      cursor: pointer;
      color: var(--texto-suave);
      font-weight: 600;
    }

    .area-de-envio input {
      display: none;
    }

    .numeros {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin: 0.75rem 0;
      font-size: 0.9rem;
    }

    .numeros .ruim strong {
      color: var(--alerta);
    }

    .faixas,
    .mudancas,
    .erros {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.25rem;
      font-size: 0.88rem;
    }

    .faixas li {
      display: flex;
      align-items: center;
      gap: 0.4rem;
    }

    .barra-faixa {
      width: 12px;
      height: 12px;
      border-radius: 3px;
      display: inline-block;
    }

    .barra-faixa.abaixo_de_50 {
      background: var(--faixa-critica);
    }
    .barra-faixa.entre_50_e_75 {
      background: var(--faixa-baixa);
    }
    .barra-faixa.entre_75_e_90 {
      background: var(--faixa-atencao);
    }
    .barra-faixa.acima_de_90 {
      background: var(--faixa-boa);
    }
    .barra-faixa.sem_dados {
      background: var(--faixa-sem-dados);
    }

    .mudancas .surge {
      color: var(--alerta);
    }

    .mudancas .some {
      color: var(--sucesso);
    }

    .erros li {
      color: var(--alerta);
    }

    .mapeamento {
      margin: 1rem 0;
      border-top: 1px solid var(--borda);
      padding-top: 0.75rem;
    }

    .mapeamento summary {
      cursor: pointer;
      font-weight: 600;
    }

    .campo-do-mapa {
      display: grid;
      gap: 0.2rem;
      margin-bottom: 0.5rem;
    }

    .obrigatorio {
      font-size: 0.7rem;
      color: var(--alerta);
      font-weight: 700;
      margin-left: 0.3rem;
    }

    .acoes {
      display: flex;
      gap: 0.6rem;
      flex-wrap: wrap;
      margin-top: 1rem;
    }

    .historico {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
    }

    .historico p {
      margin: 0;
    }

    .titulo-da-secao {
      margin: 1.5rem 0 0.75rem;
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

  protected quando(iso: string): string {
    return desdeQuando(iso);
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
