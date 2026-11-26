import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

import { Avisos as ServicoDeAvisos } from '../nucleo/avisos';
import { desdeQuando } from '../nucleo/formato';
import { Aviso, TipoAviso } from '../nucleo/modelos';

const ICONE: Record<TipoAviso, string> = {
  comunicado: '◆',
  mensagem: '◉',
  mencao: '@',
  alerta_turma: '▲',
  pedido_acesso: '⚿',
  evento: '◷',
  sistema: '≡',
};

@Component({
  selector: 'co-avisos',
  template: `
    <header class="topo">
      <h1>Avisos</h1>
      @if (servico.naoLidos() > 0) {
        <button type="button" class="discreto" (click)="marcarTodos()">
          Marcar todos como lidos
        </button>
      }
    </header>

    @if (carregando()) {
      <p class="vazio">Carregando…</p>
    } @else if (servico.lista().length === 0) {
      <p class="vazio">Nada por aqui. Quando houver comunicado ou mensagem, aparece neste lugar.</p>
    } @else {
      <ul class="lista">
        @for (aviso of servico.lista(); track aviso.id) {
          <li>
            <button
              class="aviso-item"
              type="button"
              [class.nao-lido]="!aviso.lido_em"
              (click)="abrir(aviso)"
            >
              <span class="icone" aria-hidden="true">{{ icone(aviso) }}</span>
              <span class="corpo">
                <strong>{{ aviso.titulo }}</strong>
                @if (aviso.texto) {
                  <span class="texto">{{ aviso.texto }}</span>
                }
                <span class="quando">{{ quando(aviso.criado_em) }}</span>
              </span>
              @if (!aviso.lido_em) {
                <span class="ponto" aria-label="Não lido"></span>
              }
            </button>
          </li>
        }
      </ul>
    }
  `,
  styles: `
    .topo {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 1rem;
      margin-bottom: 0.5rem;
    }

    .aviso-item {
      display: flex;
      align-items: flex-start;
      gap: 0.7rem;
      width: 100%;
      text-align: left;
      padding: 0.7rem 0.9rem;
      border-radius: var(--raio);
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      color: var(--texto);
      font-weight: 400;
      min-height: auto;
    }

    .aviso-item.nao-lido {
      border-left: 3px solid var(--primaria);
    }

    .icone {
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      flex: none;
      border-radius: 50%;
      background: var(--fundo-suave);
      color: var(--texto-suave);
    }

    .corpo {
      flex: 1;
      min-width: 0;
      display: grid;
      gap: 0.1rem;
    }

    .texto {
      font-size: 0.85rem;
      color: var(--texto-suave);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .quando {
      font-size: 0.72rem;
      color: var(--texto-suave);
    }

    .ponto {
      width: 9px;
      height: 9px;
      flex: none;
      margin-top: 0.4rem;
      border-radius: 50%;
      background: var(--primaria);
    }
  `,
})
export class Avisos {
  protected readonly servico = inject(ServicoDeAvisos);
  private readonly router = inject(Router);

  protected readonly carregando = signal(true);

  constructor() {
    void this.carregar();
  }

  private async carregar(): Promise<void> {
    try {
      await this.servico.carregar();
    } finally {
      this.carregando.set(false);
    }
  }

  protected icone(aviso: Aviso): string {
    return ICONE[aviso.tipo] ?? '≡';
  }

  protected quando(iso: string): string {
    return desdeQuando(iso);
  }

  protected async abrir(aviso: Aviso): Promise<void> {
    await this.servico.marcarLido(aviso);
    const link = aviso.link_json ?? {};
    if (link.comunicado) {
      await this.router.navigate(['/comunicados']);
    } else if (link.conversa_id) {
      await this.router.navigate(['/conversas', link.conversa_id]);
    }
  }

  protected async marcarTodos(): Promise<void> {
    await this.servico.marcarTodosLidos();
  }
}
