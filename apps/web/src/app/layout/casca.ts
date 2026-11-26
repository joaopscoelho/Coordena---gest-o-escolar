import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api } from '../nucleo/api';
import { Avisos } from '../nucleo/avisos';
import { iniciais } from '../nucleo/formato';
import { Conversa } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { TempoReal } from '../nucleo/tempo-real';

interface ItemDaBarra {
  caminho: string;
  rotulo: string;
  icone: string;
  capacidade?: string;
  selo?: 'conversas' | 'avisos';
}

const ITENS: ItemDaBarra[] = [
  { caminho: '/conversas', rotulo: 'Conversas', icone: '◉', selo: 'conversas' },
  { caminho: '/comunicados', rotulo: 'Comunicados', icone: '◆' },
  { caminho: '/avisos', rotulo: 'Avisos', icone: '◷', selo: 'avisos' },
  { caminho: '/turmas', rotulo: 'Turmas', icone: '◫' },
  { caminho: '/equipe', rotulo: 'Equipe', icone: '◇', capacidade: 'usuarios.aprovar' },
];

@Component({
  selector: 'co-casca',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <a class="pular" href="#conteudo">Pular para o conteúdo</a>

    <header>
      <a class="identidade" routerLink="/">
        <span class="marca" aria-hidden="true">≡</span>
        <span>
          <span class="nome-do-app">Coordena</span>
          <span class="nome-da-escola">{{ sessao.usuario()?.escola.nome }}</span>
        </span>
      </a>
      <a routerLink="/conta" class="avatar" [attr.aria-label]="'Minha conta'">
        {{ sigla() }}
      </a>
    </header>

    <main id="conteudo" tabindex="-1">
      <router-outlet />
    </main>

    <nav aria-label="Seções do aplicativo">
      @for (item of itensVisiveis(); track item.caminho) {
        <a
          [routerLink]="item.caminho"
          routerLinkActive="ativo"
          [routerLinkActiveOptions]="{ exact: item.caminho === '/' }"
        >
          <span class="icone" aria-hidden="true">
            {{ item.icone }}
            @if (contagem(item) > 0) {
              <span class="selo">{{ contagem(item) > 99 ? '99+' : contagem(item) }}</span>
            }
          </span>
          <span class="rotulo">{{ item.rotulo }}</span>
        </a>
      }
    </nav>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      min-height: 100dvh;
    }

    .pular {
      position: absolute;
      left: -999px;
      top: 0;
      background: var(--fundo-cartao);
      padding: 0.6rem 1rem;
      z-index: 10;
    }
    .pular:focus {
      left: 0.5rem;
      top: 0.5rem;
    }

    header {
      position: sticky;
      top: 0;
      z-index: 5;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      padding: 0.75rem 1rem;
      padding-top: max(0.75rem, env(safe-area-inset-top));
      background: var(--verde);
      color: #fff;
    }

    .identidade {
      display: flex;
      align-items: center;
      gap: 0.7rem;
      min-width: 0;
      color: inherit;
      text-decoration: none;
    }

    .identidade > span {
      display: grid;
      min-width: 0;
    }

    .marca {
      display: grid;
      place-items: center;
      width: 36px;
      height: 36px;
      border-radius: 11px;
      background: rgba(255, 255, 255, 0.16);
      font-size: 1.1rem;
    }

    .nome-do-app {
      font-weight: 700;
      letter-spacing: -0.01em;
    }

    .nome-da-escola {
      font-size: 0.78rem;
      opacity: 0.85;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 55vw;
    }

    .avatar {
      display: grid;
      place-items: center;
      width: 38px;
      height: 38px;
      border-radius: 50%;
      background: rgba(255, 255, 255, 0.2);
      color: #fff;
      font-size: 0.85rem;
      font-weight: 700;
      text-decoration: none;
      flex: none;
    }

    main {
      flex: 1;
      padding: 1rem 1rem calc(var(--altura-barra) + 1.5rem);
      max-width: 820px;
      width: 100%;
      margin-inline: auto;
    }

    nav {
      position: fixed;
      inset-inline: 0;
      bottom: 0;
      display: flex;
      background: var(--fundo-cartao);
      border-top: 1px solid var(--borda);
      padding-bottom: env(safe-area-inset-bottom);
      z-index: 5;
    }

    nav a {
      flex: 1;
      display: grid;
      gap: 0.1rem;
      place-items: center;
      min-height: var(--altura-barra);
      padding: 0.4rem 0.2rem;
      color: var(--texto-suave);
      text-decoration: none;
      font-size: 0.72rem;
      font-weight: 600;
    }

    nav a.ativo {
      color: var(--primaria);
    }

    nav .icone {
      position: relative;
      font-size: 1.25rem;
      line-height: 1;
    }

    nav .selo {
      position: absolute;
      top: -6px;
      left: 60%;
      min-width: 17px;
      padding: 0 4px;
      border-radius: 999px;
      background: var(--alerta);
      color: #fff;
      font-size: 0.62rem;
      font-weight: 700;
      line-height: 17px;
      text-align: center;
    }

    @media (prefers-color-scheme: dark) {
      nav .selo {
        color: #2a0e07;
      }
    }

    @media (min-width: 720px) {
      main {
        padding-bottom: 2rem;
      }
      nav {
        position: sticky;
        top: 0;
        border-top: 0;
        border-bottom: 1px solid var(--borda);
        max-width: 820px;
        margin-inline: auto;
        border-radius: 0 0 var(--raio) var(--raio);
      }
    }
  `,
})
export class Casca {
  protected readonly sessao = inject(Sessao);
  private readonly api = inject(Api);
  private readonly avisos = inject(Avisos);
  private readonly tempoReal = inject(TempoReal);

  private readonly conversasNaoLidas = signal(0);

  constructor() {
    // O canal de tempo real fica aberto enquanto o app estiver na tela (RF07).
    this.tempoReal.ligar();
    this.tempoReal.ao('mensagem.nova', () => void this.atualizarSelos());
    this.tempoReal.ao('aviso.novo', () => void this.atualizarSelos());
    void this.atualizarSelos();
  }

  private async atualizarSelos(): Promise<void> {
    await this.avisos.contar();
    try {
      const conversas = await firstValueFrom(this.api.get<Conversa[]>('/conversas'));
      this.conversasNaoLidas.set(
        conversas.reduce((total, conversa) => total + conversa.nao_lidas, 0),
      );
    } catch {
      // Sem rede: mantém o número anterior.
    }
  }

  protected contagem(item: ItemDaBarra): number {
    if (item.selo === 'conversas') {
      return this.conversasNaoLidas();
    }
    if (item.selo === 'avisos') {
      return this.avisos.naoLidos();
    }
    return 0;
  }

  protected readonly sigla = computed(() => {
    const usuario = this.sessao.usuario();
    return usuario ? iniciais(usuario.nome) : '?';
  });

  protected readonly itensVisiveis = computed(() =>
    ITENS.filter((item) => !item.capacidade || this.sessao.pode(item.capacidade)),
  );
}
