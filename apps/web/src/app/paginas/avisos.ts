import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

import { Avisos as ServicoDeAvisos } from '../nucleo/avisos';
import { quandoCurto } from '../nucleo/formato';
import { Aviso, TipoAviso } from '../nucleo/modelos';
import { Icone } from '../ui/icone';

const ICONE: Record<TipoAviso, string> = {
  comunicado: 'mega',
  mensagem: 'chat',
  mencao: 'chat',
  alerta_turma: 'alert',
  pedido_acesso: 'unlock',
  evento: 'cal',
  sistema: 'info',
};

@Component({
  selector: 'co-avisos',
  imports: [Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in" style="max-width: 860px">
          <div class="page-head">
            <div>
              <h1 class="view-title">Avisos</h1>
              <p class="sub">
                Com o app instalado pelo navegador, estes avisos também chegam como notificação no
                celular.
              </p>
            </div>
            <div class="toolbar">
              @if (servico.naoLidos() > 0) {
                <button class="btn" type="button" (click)="marcarTodos()">
                  <co-i nome="check2" tam="sm" />Marcar todos como lidos
                </button>
              }
            </div>
          </div>

          <section class="panel" aria-label="Lista de avisos">
            @if (carregando()) {
              <p class="empty-list">Carregando…</p>
            } @else if (servico.lista().length === 0) {
              <p class="empty-list">Nenhum aviso agora.</p>
            } @else {
              @for (aviso of servico.lista(); track aviso.id) {
                <button class="nrow" type="button" (click)="abrir(aviso)">
                  <span
                    class="avatar sm grp"
                    [attr.data-c]="aviso.lido_em ? 6 : 1"
                    aria-hidden="true"
                  >
                    <co-i [nome]="icone(aviso)" />
                  </span>
                  <span>
                    <b>{{ aviso.titulo }}</b>
                    @if (aviso.texto) {
                      <small>{{ aviso.texto }}</small>
                    }
                  </span>
                  <span class="when">{{ quando(aviso.criado_em) }}</span>
                </button>
              }
            }
          </section>

          <div class="info-strip">
            <co-i nome="info" tam="sm" />
            <span>
              A notificação no celular funciona com o app instalado pelo navegador. No Android,
              direto; no iPhone, depois de adicionar o app à tela de início, a partir do iOS 16.4.
            </span>
          </div>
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
    return ICONE[aviso.tipo] ?? 'bell';
  }

  protected quando(iso: string): string {
    return quandoCurto(iso);
  }

  protected async abrir(aviso: Aviso): Promise<void> {
    await this.servico.marcarLido(aviso);
    const link = aviso.link_json ?? {};
    if (link.conversa_id) {
      await this.router.navigate(['/conversas', link.conversa_id]);
    }
  }

  protected async marcarTodos(): Promise<void> {
    await this.servico.marcarTodosLidos();
  }
}
