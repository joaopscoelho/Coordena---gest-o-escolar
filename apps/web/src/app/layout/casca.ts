import { Component, computed, inject, signal } from '@angular/core';
import {
  NavigationEnd,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { filter } from 'rxjs/operators';
import { firstValueFrom } from 'rxjs';

import { Api } from '../nucleo/api';
import { Avisos } from '../nucleo/avisos';
import { corDoAvatar, iniciais } from '../nucleo/formato';
import { Conversa } from '../nucleo/modelos';
import { NOME_DO_PERFIL } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { TempoReal } from '../nucleo/tempo-real';
import { Icone } from '../ui/icone';

interface ItemDoTrilho {
  caminho: string;
  rotulo: string;
  icone: string;
  selo?: 'conversas' | 'avisos';
}

const ITENS: ItemDoTrilho[] = [
  { caminho: '/conversas', rotulo: 'Conversas', icone: 'chat', selo: 'conversas' },
  { caminho: '/frequencia', rotulo: 'Frequência', icone: 'chart' },
  { caminho: '/calendario', rotulo: 'Calendário', icone: 'cal' },
  { caminho: '/arquivos', rotulo: 'Arquivos', icone: 'folder' },
  { caminho: '/avisos', rotulo: 'Avisos', icone: 'bell', selo: 'avisos' },
];

@Component({
  selector: 'co-casca',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icone],
  template: `
    <a class="sr pular" href="#conteudo">Pular para o conteúdo</a>

    <header class="pbar">
      <a class="brand" routerLink="/conversas">
        <svg aria-hidden="true"><use href="#logo" /></svg>
        <span class="brand-name">Coordena</span>
      </a>
      <span class="pbar-note">{{ sessao.usuario()?.escola.nome }}</span>

      <div class="pbar-actions">
        <button
          class="who"
          type="button"
          aria-haspopup="menu"
          [attr.aria-expanded]="menuAberto()"
          (click)="alternarMenu($event)"
        >
          <span class="avatar xs" [attr.data-c]="cor()" aria-hidden="true">{{ sigla() }}</span>
          <span
            >{{ sessao.primeiroNome() }} <small>· {{ papel() }}</small></span
          >
          <co-i nome="down" tam="sm" />
        </button>
      </div>
    </header>

    @if (menuAberto()) {
      <div class="menu" role="menu" [style.top.px]="menuY()" [style.right.px]="16">
        <div class="lbl2" style="padding: 6px 10px 8px">
          <b>{{ sessao.usuario()?.nome }}</b>
          <small>{{ sessao.usuario()?.email }}</small>
        </div>
        <div class="sep"></div>
        <a role="menuitem" routerLink="/conta" (click)="fecharMenu()">
          <co-i nome="user" />Minha conta
        </a>
        <a role="menuitem" routerLink="/turmas" (click)="fecharMenu()">
          <co-i nome="book" />Turmas e professores
        </a>
        @if (sessao.pode('usuarios.aprovar')) {
          <a role="menuitem" routerLink="/equipe" (click)="fecharMenu()">
            <co-i nome="users" />Equipe da escola
          </a>
        }
        <div class="sep"></div>
        <button type="button" role="menuitem" (click)="trocarDePerfil()">
          <co-i nome="logout" />Trocar de perfil
        </button>
      </div>
    }

    <main class="root" id="conteudo" tabindex="-1">
      <div class="app" [attr.data-view]="vista()" [class.chat-open]="conversaAberta()">
        <nav class="rail" aria-label="Seções do app">
          <div class="rail-logo">
            <svg aria-hidden="true"><use href="#logo" /></svg>
          </div>
          @for (item of ITENS; track item.caminho) {
            <a
              class="rail-btn"
              [routerLink]="item.caminho"
              routerLinkActive="ativo"
              [attr.aria-label]="item.rotulo"
            >
              <co-i [nome]="item.icone" tam="lg" />
              <span>{{ item.rotulo }}</span>
              @if (contagem(item) > 0) {
                <b class="badge">{{ contagem(item) > 99 ? '99+' : contagem(item) }}</b>
              }
            </a>
          }
          <button
            class="rail-me"
            type="button"
            aria-label="Minha conta"
            (click)="alternarMenu($event)"
          >
            <span class="avatar sm" [attr.data-c]="cor()" aria-hidden="true">{{ sigla() }}</span>
          </button>
        </nav>

        <router-outlet />
      </div>
    </main>
  `,
  styles: `
    :host {
      display: contents;
    }

    .pular:focus {
      position: static !important;
      width: auto;
      height: auto;
      clip: auto;
      padding: 0.5rem 0.75rem;
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
    }

    .menu {
      top: 56px;
      right: 16px;
    }
  `,
})
export class Casca {
  protected readonly sessao = inject(Sessao);
  private readonly api = inject(Api);
  private readonly avisos = inject(Avisos);
  private readonly tempoReal = inject(TempoReal);
  private readonly router = inject(Router);

  protected readonly ITENS = ITENS;
  private readonly conversasNaoLidas = signal(0);
  protected readonly menuAberto = signal(false);
  protected readonly menuY = signal(56);

  private readonly url = signal(this.router.url);

  constructor() {
    this.router.events
      .pipe(filter((evento): evento is NavigationEnd => evento instanceof NavigationEnd))
      .subscribe((evento) => {
        this.url.set(evento.urlAfterRedirects);
        this.menuAberto.set(false);
      });

    // O canal de tempo real fica aberto enquanto o app estiver na tela (RF07).
    this.tempoReal.ligar();
    this.tempoReal.ao('mensagem.nova', () => void this.atualizarSelos());
    this.tempoReal.ao('aviso.novo', () => void this.atualizarSelos());
    void this.atualizarSelos();
  }

  /** O grid do app tem três colunas nas conversas e duas nas outras telas. */
  protected readonly vista = computed(() => (this.url().startsWith('/conversas') ? 'chat' : 'page'));

  /** No celular, com uma conversa aberta a lista sai da tela. */
  protected readonly conversaAberta = computed(() => /^\/conversas\/[^/]+/.test(this.url()));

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

  protected contagem(item: ItemDoTrilho): number {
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

  protected readonly cor = computed(() => {
    const usuario = this.sessao.usuario();
    return usuario ? corDoAvatar(usuario.nome) : 1;
  });

  protected readonly papel = computed(() => {
    const usuario = this.sessao.usuario();
    return usuario ? NOME_DO_PERFIL[usuario.perfil] : '';
  });

  protected alternarMenu(evento: MouseEvent): void {
    const alvo = evento.currentTarget as HTMLElement;
    const caixa = alvo.getBoundingClientRect();
    this.menuY.set(Math.min(caixa.bottom + 6, window.innerHeight - 20));
    this.menuAberto.update((aberto) => !aberto);
  }

  protected fecharMenu(): void {
    this.menuAberto.set(false);
  }

  protected async trocarDePerfil(): Promise<void> {
    this.fecharMenu();
    await this.sessao.sair();
  }
}
