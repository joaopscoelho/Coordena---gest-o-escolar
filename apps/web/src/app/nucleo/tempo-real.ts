import { DestroyRef, Injectable, inject, signal } from '@angular/core';

import { ambiente } from '../../ambiente/ambiente';

export interface EventoDoServidor {
  evento: string;
  dados: Record<string, unknown>;
}

const ESPERAS_PARA_RECONECTAR = [1000, 2000, 5000, 10000, 30000];

/**
 * Canal de tempo real (RF07). Reconecta sozinho: a rede da escola cai.
 */
@Injectable({ providedIn: 'root' })
export class TempoReal {
  private socket?: WebSocket;
  private tentativas = 0;
  private reconectando?: ReturnType<typeof setTimeout>;
  private desligado = false;

  private readonly ouvintes = new Map<string, Set<(dados: Record<string, unknown>) => void>>();

  readonly conectado = signal(false);

  constructor() {
    inject(DestroyRef).onDestroy(() => this.desligar());
  }

  private get url(): string {
    const base = ambiente.urlDaApi.startsWith('http')
      ? ambiente.urlDaApi
      : `${location.origin}${ambiente.urlDaApi}`;
    return `${base.replace(/^http/, 'ws')}/ws`;
  }

  ligar(): void {
    this.desligado = false;
    if (this.socket && this.socket.readyState <= WebSocket.OPEN) {
      return;
    }

    const socket = new WebSocket(this.url);
    this.socket = socket;

    socket.onopen = () => {
      this.tentativas = 0;
      this.conectado.set(true);
    };

    socket.onmessage = (evento) => {
      try {
        const pacote = JSON.parse(evento.data as string) as EventoDoServidor;
        this.ouvintes.get(pacote.evento)?.forEach((ouvinte) => ouvinte(pacote.dados));
      } catch {
        // Pacote fora do formato: nada a fazer além de ignorar.
      }
    };

    socket.onclose = (evento) => {
      this.conectado.set(false);
      // 4401: a sessão não vale mais. Reconectar não resolveria.
      if (!this.desligado && evento.code !== 4401) {
        this.agendarReconexao();
      }
    };

    socket.onerror = () => socket.close();
  }

  private agendarReconexao(): void {
    const espera =
      ESPERAS_PARA_RECONECTAR[Math.min(this.tentativas, ESPERAS_PARA_RECONECTAR.length - 1)];
    this.tentativas += 1;
    clearTimeout(this.reconectando);
    this.reconectando = setTimeout(() => this.ligar(), espera);
  }

  desligar(): void {
    this.desligado = true;
    clearTimeout(this.reconectando);
    this.socket?.close();
    this.socket = undefined;
    this.conectado.set(false);
  }

  /** Registra um ouvinte e devolve a função que o remove. */
  ao(evento: string, ouvinte: (dados: Record<string, unknown>) => void): () => void {
    const conjunto = this.ouvintes.get(evento) ?? new Set();
    conjunto.add(ouvinte);
    this.ouvintes.set(evento, conjunto);
    return () => conjunto.delete(ouvinte);
  }

  enviar(evento: string, dados: Record<string, unknown> = {}): void {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ evento, ...dados }));
    }
  }

  avisarQueEstaDigitando(conversaId: number): void {
    this.enviar('digitando', { conversa_id: conversaId });
  }
}
