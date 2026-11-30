import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { porcentagem } from '../nucleo/formato';
import { RelacaoDoConselhoTutelar } from '../nucleo/modelos';
import { Icone } from '../ui/icone';

@Component({
  selector: 'co-conselho-tutelar',
  imports: [RouterLink, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <a class="link" routerLink="/frequencia">‹ Voltar para a frequência</a>
              <h1 class="view-title">Conselho Tutelar</h1>
              <p class="sub">
                <span class="scope"><co-i nome="scale" tam="sm" />LDB, art. 12, VIII</span>
                <span>Limite de 7,5% dos dias letivos</span>
              </p>
            </div>
            @let dados = relacao();
            @if (dados && dados.total > 0) {
              <div class="toolbar">
                <button class="btn primary" type="button" (click)="copiar(dados.texto)">
                  <co-i nome="copy" tam="sm" />Copiar relação
                </button>
              </div>
            }
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }
          @if (copiado()) {
            <div class="okbox" role="status">
              <co-i nome="check" tam="sm" />
              <span
                >Relação copiada. Dá para colar no ofício ou no e-mail para o Conselho
                Tutelar.</span
              >
            </div>
          }

          @if (!dados) {
            <p class="muted">Carregando…</p>
          } @else if (dados.total === 0) {
            <div class="okbox">
              <co-i nome="check" tam="sm" />
              <span
                >Nenhum aluno acima do limite neste momento. O limite é de 7,5% dos dias letivos
                (LDB, art. 12, VIII).</span
              >
            </div>
          } @else {
            <div class="info-strip">
              <co-i nome="info" tam="sm" />
              <span>
                {{ dados.total }} alunos passaram do limite legal de faltas. A relação já indica
                quantas faltas foram justificadas: atestado justifica, mas a falta continua
                contando.
              </span>
            </div>

            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Alunos acima do limite</h2>
                  <p>Na mesma ordem em que entram na relação copiada.</p>
                </div>
              </div>
              <div class="panel-b">
                <div class="tbl-wrap">
                  <table class="tbl">
                    <thead>
                      <tr>
                        <th>Aluno</th>
                        <th class="r">Frequência</th>
                        <th class="r">Faltas</th>
                        <th class="r">Limite</th>
                        <th class="r">Justificadas</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (linha of dados.linhas; track linha.matricula) {
                        <tr>
                          <td class="stu">
                            <b>{{ linha.nome }}</b>
                            <small>{{ linha.turma }} · {{ linha.matricula }}</small>
                          </td>
                          <td class="r num">{{ presenca(linha.percentual_presenca) }}</td>
                          <td class="r num">{{ linha.faltas }}/{{ linha.dias_letivos }}</td>
                          <td class="r num">{{ linha.limite }}</td>
                          <td class="r num">{{ linha.faltas_justificadas || '—' }}</td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
              </div>
            </section>

            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Texto que será copiado</h2>
                  <p>Pronto para colar no ofício ou no e-mail.</p>
                </div>
              </div>
              <div class="panel-b">
                <pre class="code">{{ dados.texto }}</pre>
              </div>
            </section>
          }
        </div>
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
    }

    pre.code {
      margin: 0;
      white-space: pre-wrap;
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
