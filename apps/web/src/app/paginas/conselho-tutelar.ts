import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { porcentagem } from '../nucleo/formato';
import { RelacaoDoConselhoTutelar } from '../nucleo/modelos';

@Component({
  selector: 'co-conselho-tutelar',
  imports: [RouterLink],
  template: `
    <header class="topo">
      <a routerLink="/frequencia" class="voltar" aria-label="Voltar">‹</a>
      <h1>Conselho Tutelar</h1>
    </header>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }
    @if (copiado()) {
      <p class="aviso sucesso" role="status">Relação copiada.</p>
    }

    @let dados = relacao();
    @if (!dados) {
      <p class="vazio">Carregando…</p>
    } @else if (dados.total === 0) {
      <p class="vazio">
        Nenhum aluno acima do limite neste momento. O limite é de 7,5% dos dias letivos (LDB, art.
        12, VIII).
      </p>
    } @else {
      <p class="ajuda">
        {{ dados.total }} alunos passaram do limite legal de faltas. A relação já indica quantas
        faltas foram justificadas — atestado justifica, mas a falta continua contando.
      </p>

      <div class="acoes">
        <button type="button" (click)="copiar(dados.texto)">Copiar relação</button>
      </div>

      <ul class="lista">
        @for (linha of dados.linhas; track linha.matricula) {
          <li class="cartao">
            <div class="cabecalho">
              <strong>{{ linha.nome }}</strong>
              <span class="etiqueta alerta">{{ presenca(linha.percentual_presenca) }}</span>
            </div>
            <p class="ajuda">matrícula {{ linha.matricula }} · turma {{ linha.turma }}</p>
            <p class="numeros">
              {{ linha.faltas }} faltas em {{ linha.dias_letivos }} dias letivos · limite
              {{ linha.limite }} · {{ linha.faltas_justificadas || 'nenhuma' }} justificada(s)
            </p>
          </li>
        }
      </ul>

      <details class="texto-pronto">
        <summary>Ver o texto que será copiado</summary>
        <pre>{{ dados.texto }}</pre>
      </details>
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

    .acoes {
      margin: 0.75rem 0 1rem;
    }

    .cabecalho {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
    }

    .numeros {
      margin: 0.3rem 0 0;
      font-size: 0.88rem;
    }

    .texto-pronto {
      margin-top: 1.25rem;
    }

    .texto-pronto summary {
      cursor: pointer;
      font-weight: 600;
    }

    pre {
      white-space: pre-wrap;
      font-size: 0.8rem;
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      padding: 0.75rem;
      overflow-x: auto;
    }
  `,
})
export class ConselhoTutelar {
  private readonly api = inject(Api);

  protected readonly relacao = signal<RelacaoDoConselhoTutelar | null>(null);
  protected readonly erro = signal<string | null>(null);
  protected readonly copiado = signal(false);

  constructor() {
    void this.carregar();
  }

  private async carregar(): Promise<void> {
    try {
      this.relacao.set(
        await firstValueFrom(this.api.get<RelacaoDoConselhoTutelar>('/conselho-tutelar/relacao')),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui gerar a relação.');
    }
  }

  protected presenca(valor: number | null): string {
    return porcentagem(valor, 0);
  }

  protected async copiar(texto: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(texto);
      this.copiado.set(true);
      setTimeout(() => this.copiado.set(false), 3000);
    } catch {
      this.erro.set('O navegador não deixou copiar. Abra o texto abaixo e copie à mão.');
    }
  }
}
