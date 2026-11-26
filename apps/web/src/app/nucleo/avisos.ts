import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Api } from './api';
import { Aviso } from './modelos';
import { TempoReal } from './tempo-real';

/** Central de avisos (RF37). O contador alimenta o selo da barra inferior. */
@Injectable({ providedIn: 'root' })
export class Avisos {
  private readonly api = inject(Api);
  private readonly tempoReal = inject(TempoReal);

  readonly naoLidos = signal(0);
  readonly lista = signal<Aviso[]>([]);

  constructor() {
    this.tempoReal.ao('aviso.novo', () => this.naoLidos.update((total) => total + 1));
    this.tempoReal.ao('mensagem.nova', () => void this.contar());
  }

  async contar(): Promise<void> {
    try {
      const { nao_lidos } = await firstValueFrom(
        this.api.get<{ nao_lidos: number }>('/avisos/contagem'),
      );
      this.naoLidos.set(nao_lidos);
    } catch {
      // Sem conexão: deixa o contador como está.
    }
  }

  async carregar(): Promise<void> {
    this.lista.set(await firstValueFrom(this.api.get<Aviso[]>('/avisos')));
    await this.contar();
  }

  async marcarLido(aviso: Aviso): Promise<void> {
    if (aviso.lido_em) {
      return;
    }
    await firstValueFrom(this.api.post(`/avisos/${aviso.id}/lido`));
    this.lista.update((avisos) =>
      avisos.map((item) =>
        item.id === aviso.id ? { ...item, lido_em: new Date().toISOString() } : item,
      ),
    );
    this.naoLidos.update((total) => Math.max(total - 1, 0));
  }

  async marcarTodosLidos(): Promise<void> {
    await firstValueFrom(this.api.post('/avisos/lidos'));
    const agora = new Date().toISOString();
    this.lista.update((avisos) =>
      avisos.map((item) => ({ ...item, lido_em: item.lido_em ?? agora })),
    );
    this.naoLidos.set(0);
  }
}
