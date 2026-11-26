import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { dataCurta, desdeQuando } from '../nucleo/formato';
import { Comunicado, LeiturasDoComunicado } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

@Component({
  selector: 'co-comunicados',
  imports: [FormsModule],
  template: `
    <h1>Comunicados</h1>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }
    @if (sucesso()) {
      <p class="aviso sucesso" role="status">{{ sucesso() }}</p>
    }

    @if (podePublicar()) {
      <details class="cartao" [open]="formularioAberto()">
        <summary (click)="formularioAberto.set(!formularioAberto())">Publicar comunicado</summary>
        <form (ngSubmit)="publicar()">
          <div class="campo">
            <label for="titulo">Título</label>
            <input id="titulo" name="titulo" [(ngModel)]="titulo" maxlength="160" />
          </div>
          <div class="campo">
            <label for="texto">Texto</label>
            <textarea id="texto" name="texto" rows="4" [(ngModel)]="texto"></textarea>
          </div>
          <div class="campo">
            <label for="prazo">Prazo (opcional)</label>
            <input id="prazo" name="prazo" type="date" [(ngModel)]="prazo" />
          </div>
          <label class="opcao">
            <input type="checkbox" name="confirmacao" [(ngModel)]="pedeConfirmacao" />
            <span>Pedir confirmação de leitura</span>
          </label>
          <label class="opcao">
            <input type="checkbox" name="urgente" [(ngModel)]="urgente" />
            <span>Urgente — avisa fora do horário e no fim de semana</span>
          </label>
          <button type="submit" [disabled]="!podeEnviar() || salvando()">
            {{ salvando() ? 'Publicando…' : 'Publicar' }}
          </button>
        </form>
      </details>
    }

    @if (carregando()) {
      <p class="vazio">Carregando…</p>
    } @else if (comunicados().length === 0) {
      <p class="vazio">Nenhum comunicado publicado.</p>
    } @else {
      <ul class="lista">
        @for (item of comunicados(); track item.mensagem_id) {
          <li class="cartao" [class.urgente]="item.urgente">
            <header>
              <h2>{{ item.titulo }}</h2>
              @if (item.urgente) {
                <span class="etiqueta alerta">urgente</span>
              }
            </header>
            <p class="detalhe">
              {{ item.autor?.nome }} · {{ quando(item.publicado_em) }}
              @if (item.prazo) {
                · prazo {{ data(item.prazo) }}
              }
            </p>
            <p class="texto">{{ item.texto }}</p>

            @if (item.pede_confirmacao) {
              <div class="confirmacao">
                @if (item.confirmado) {
                  <span class="etiqueta sucesso">Você confirmou</span>
                } @else {
                  <button type="button" (click)="confirmar(item)">Confirmo que li</button>
                }

                @if (podePublicar()) {
                  <span class="contagem">
                    {{ item.confirmacoes }} de {{ item.total_de_pessoas }} confirmaram
                  </span>
                  <button type="button" class="discreto" (click)="verLeituras(item)">
                    {{ leituras()?.mensagem_id === item.mensagem_id ? 'Fechar' : 'Ver quem falta' }}
                  </button>
                }
              </div>
            }

            @if (podePublicar() && leituras()?.mensagem_id === item.mensagem_id) {
              <div class="leituras">
                <div>
                  <h3>Confirmaram ({{ leituras()!.confirmaram.length }})</h3>
                  <ul>
                    @for (pessoa of leituras()!.confirmaram; track pessoa.usuario_id) {
                      <li>{{ pessoa.nome }}</li>
                    } @empty {
                      <li class="ajuda">Ninguém ainda.</li>
                    }
                  </ul>
                </div>
                <div>
                  <h3>Faltam ({{ leituras()!.faltam.length }})</h3>
                  <ul>
                    @for (pessoa of leituras()!.faltam; track pessoa.usuario_id) {
                      <li>
                        {{ pessoa.nome }}
                        @if (pessoa.lembrado_em) {
                          <span class="ajuda">lembrado {{ quando(pessoa.lembrado_em) }}</span>
                        }
                      </li>
                    } @empty {
                      <li class="ajuda">Todo mundo confirmou.</li>
                    }
                  </ul>
                </div>
                @if (leituras()!.faltam.length > 0) {
                  <button type="button" class="secundario" (click)="lembrar(item)">
                    Mandar lembrete para quem falta
                  </button>
                }
              </div>
            }
          </li>
        }
      </ul>
    }
  `,
  styles: `
    details.cartao {
      margin-bottom: 1.25rem;
    }

    summary {
      font-weight: 700;
      cursor: pointer;
    }

    details form {
      margin-top: 1rem;
    }

    .opcao {
      display: flex;
      align-items: flex-start;
      gap: 0.5rem;
      margin-bottom: 0.75rem;
      font-weight: 500;
      color: var(--texto);
    }

    .opcao input {
      width: auto;
      min-height: auto;
      margin-top: 0.2rem;
      accent-color: var(--primaria);
    }

    li.cartao.urgente {
      border-left: 4px solid var(--alerta);
    }

    header {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      flex-wrap: wrap;
    }

    h2 {
      margin: 0;
      font-size: 1.05rem;
    }

    h3 {
      font-size: 0.85rem;
      margin: 0 0 0.3rem;
      color: var(--texto-suave);
    }

    .detalhe {
      margin: 0.1rem 0 0.5rem;
      font-size: 0.8rem;
      color: var(--texto-suave);
    }

    .texto {
      white-space: pre-wrap;
      margin-bottom: 0.75rem;
    }

    .confirmacao {
      display: flex;
      align-items: center;
      gap: 0.6rem;
      flex-wrap: wrap;
      border-top: 1px solid var(--borda);
      padding-top: 0.6rem;
    }

    .contagem {
      font-size: 0.82rem;
      color: var(--texto-suave);
    }

    .leituras {
      display: grid;
      gap: 0.75rem;
      margin-top: 0.75rem;
      padding-top: 0.75rem;
      border-top: 1px solid var(--borda);
      font-size: 0.88rem;
    }

    .leituras ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.2rem;
    }

    .leituras .ajuda {
      font-size: 0.78rem;
    }
  `,
})
export class Comunicados {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);

  protected readonly comunicados = signal<Comunicado[]>([]);
  protected readonly leituras = signal<LeiturasDoComunicado | null>(null);
  protected readonly carregando = signal(true);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly sucesso = signal<string | null>(null);
  protected readonly formularioAberto = signal(false);

  protected readonly titulo = signal('');
  protected readonly texto = signal('');
  protected readonly prazo = signal('');
  protected readonly pedeConfirmacao = signal(true);
  protected readonly urgente = signal(false);

  protected readonly podePublicar = computed(() => this.sessao.pode('comunicados.publicar'));
  protected readonly podeEnviar = computed(
    () => this.titulo().trim().length >= 3 && this.texto().trim().length >= 3,
  );

  constructor() {
    void this.carregar();
  }

  private async carregar(): Promise<void> {
    this.carregando.set(true);
    try {
      this.comunicados.set(await firstValueFrom(this.api.get<Comunicado[]>('/comunicados')));
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui carregar.');
    } finally {
      this.carregando.set(false);
    }
  }

  protected quando(iso: string): string {
    return desdeQuando(iso);
  }

  protected data(iso: string): string {
    return dataCurta(iso);
  }

  protected async publicar(): Promise<void> {
    this.salvando.set(true);
    this.erro.set(null);
    try {
      await firstValueFrom(
        this.api.post<Comunicado>('/comunicados', {
          titulo: this.titulo().trim(),
          texto: this.texto().trim(),
          prazo: this.prazo() || null,
          pede_confirmacao: this.pedeConfirmacao(),
          urgente: this.urgente(),
        }),
      );
      this.titulo.set('');
      this.texto.set('');
      this.prazo.set('');
      this.urgente.set(false);
      this.formularioAberto.set(false);
      this.sucesso.set('Comunicado publicado para a equipe.');
      await this.carregar();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui publicar.');
    } finally {
      this.salvando.set(false);
    }
  }

  protected async confirmar(item: Comunicado): Promise<void> {
    try {
      await firstValueFrom(this.api.post(`/comunicados/${item.mensagem_id}/confirmacao`));
      this.comunicados.update((lista) =>
        lista.map((outro) =>
          outro.mensagem_id === item.mensagem_id
            ? { ...outro, confirmado: true, confirmacoes: outro.confirmacoes + 1 }
            : outro,
        ),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui confirmar.');
    }
  }

  protected async verLeituras(item: Comunicado): Promise<void> {
    if (this.leituras()?.mensagem_id === item.mensagem_id) {
      this.leituras.set(null);
      return;
    }
    this.leituras.set(
      await firstValueFrom(
        this.api.get<LeiturasDoComunicado>(`/comunicados/${item.mensagem_id}/leituras`),
      ),
    );
  }

  protected async lembrar(item: Comunicado): Promise<void> {
    const { lembrados } = await firstValueFrom(
      this.api.post<{ lembrados: number }>(`/comunicados/${item.mensagem_id}/lembrete`),
    );
    this.sucesso.set(
      lembrados === 1
        ? 'Lembrete enviado para 1 pessoa.'
        : `Lembrete enviado para ${lembrados} pessoas.`,
    );
    await this.verLeituras(item);
    await this.verLeituras(item);
  }
}
