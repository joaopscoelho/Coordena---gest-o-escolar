import { Injectable, inject, signal } from '@angular/core';
import { SwPush } from '@angular/service-worker';
import { firstValueFrom } from 'rxjs';

import { Api } from './api';
import { PreferenciaDeNotificacao } from './modelos';

/** Inscrição em Web Push e o silêncio combinado com a escola (RF38). */
@Injectable({ providedIn: 'root' })
export class Push {
  private readonly api = inject(Api);
  private readonly swPush = inject(SwPush, { optional: true });

  readonly suportado = signal(typeof Notification !== 'undefined' && !!this.swPush?.isEnabled);
  readonly inscrito = signal(false);
  readonly erro = signal<string | null>(null);

  async verificarInscricao(): Promise<void> {
    if (!this.swPush?.isEnabled) {
      return;
    }
    const inscricao = await firstValueFrom(this.swPush.subscription);
    this.inscrito.set(!!inscricao);
  }

  async ativar(): Promise<boolean> {
    this.erro.set(null);
    if (!this.swPush?.isEnabled) {
      this.erro.set(
        'As notificações só funcionam com o app instalado na tela de início. No iPhone, use Compartilhar > Adicionar à Tela de Início.',
      );
      return false;
    }

    const { chave, configurado } = await firstValueFrom(
      this.api.get<{ chave: string; configurado: boolean }>('/push/chave-publica'),
    );
    if (!configurado) {
      this.erro.set('O servidor ainda não tem as chaves de notificação configuradas.');
      return false;
    }

    try {
      const inscricao = await this.swPush.requestSubscription({ serverPublicKey: chave });
      const bruta = inscricao.toJSON() as { endpoint?: string; keys?: Record<string, string> };
      await firstValueFrom(
        this.api.post('/push/inscricoes', {
          endpoint: bruta.endpoint,
          chaves: bruta.keys ?? {},
          agente: navigator.userAgent.slice(0, 255),
        }),
      );
      this.inscrito.set(true);
      return true;
    } catch {
      this.erro.set('Você precisa permitir as notificações no navegador.');
      return false;
    }
  }

  async desativar(): Promise<void> {
    if (!this.swPush?.isEnabled) {
      return;
    }
    const inscricao = await firstValueFrom(this.swPush.subscription);
    if (inscricao) {
      await firstValueFrom(
        this.api.delete(`/push/inscricoes?endpoint=${encodeURIComponent(inscricao.endpoint)}`),
      );
      await this.swPush.unsubscribe().catch(() => undefined);
    }
    this.inscrito.set(false);
  }

  preferencias(): Promise<PreferenciaDeNotificacao> {
    return firstValueFrom(this.api.get<PreferenciaDeNotificacao>('/push/preferencias'));
  }

  salvarPreferencias(
    mudancas: Partial<PreferenciaDeNotificacao>,
  ): Promise<PreferenciaDeNotificacao> {
    return firstValueFrom(this.api.put<PreferenciaDeNotificacao>('/push/preferencias', mudancas));
  }
}
