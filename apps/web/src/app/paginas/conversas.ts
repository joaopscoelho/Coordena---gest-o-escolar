import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { corDoAvatar, iniciais, quandoCurto } from '../nucleo/formato';
import { Conversa, TipoConversa, UsuarioResumo } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { TempoReal } from '../nucleo/tempo-real';
import { Icone } from '../ui/icone';

type Filtro = 'todas' | 'nao_lidas' | 'turma' | 'individual';

const FILTROS: { valor: Filtro; rotulo: string }[] = [
  { valor: 'todas', rotulo: 'Todas' },
  { valor: 'nao_lidas', rotulo: 'Não lidas' },
  { valor: 'turma', rotulo: 'Turmas' },
  { valor: 'individual', rotulo: 'Pessoas' },
];

/** Ícone e cor do avatar de cada tipo de conversa, como no desenho aprovado. */
const AVATAR_DO_TIPO: Record<
  Exclude<TipoConversa, 'individual'>,
  { icone: string; cor: number }
> = {
  canal: { icone: 'mega', cor: 1 },
  grupo: { icone: 'users', cor: 3 },
  turma: { icone: 'book', cor: 5 },
};

@Component({
  selector: 'co-conversas',
  imports: [FormsModule, RouterLink, RouterLinkActive, RouterOutlet, Icone],
  template: `
    <section class="list" aria-label="Lista de conversas">
      <div class="list-head">
        <div class="row-between">
          <h1 class="view-title">Conversas</h1>
          <button
            class="icon-btn"
            type="button"
            aria-label="Nova conversa"
            title="Nova conversa"
            (click)="abrirNova()"
          >
            <co-i nome="plus" />
          </button>
        </div>

        <label class="search">
          <span class="sr">Buscar conversa ou pessoa</span>
          <co-i nome="search" tam="sm" />
          <input
            type="search"
            name="busca"
            placeholder="Buscar conversa ou pessoa"
            [(ngModel)]="busca"
            (ngModelChange)="recarregarComAtraso()"
          />
        </label>

        <div class="chips" role="group" aria-label="Filtrar conversas">
          @for (f of filtros; track f.valor) {
            <button
              class="chip"
              type="button"
              [attr.aria-pressed]="filtro() === f.valor"
              (click)="trocarFiltro(f.valor)"
            >
              {{ f.rotulo }}
            </button>
          }
        </div>
      </div>

      <div class="conv-list">
        @if (erro()) {
          <p class="empty-list" role="alert">{{ erro() }}</p>
        } @else if (carregando()) {
          <p class="empty-list">Carregando…</p>
        } @else if (conversas().length === 0) {
          <p class="empty-list">
            @if (busca() || filtro() !== 'todas') {
              Nenhuma conversa encontrada com esse filtro.
            } @else {
              Nenhuma conversa ainda.
            }
          </p>
        } @else {
          @if (fixadas().length) {
            <div class="conv-sec">Fixada</div>
            @for (conversa of fixadas(); track conversa.id) {
              <a
                class="conv"
                [class.unread]="conversa.nao_lidas > 0"
                [routerLink]="['/conversas', conversa.id]"
                routerLinkActive="ativo"
              >
                <span
                  class="avatar"
                  [class.grp]="conversa.tipo !== 'individual'"
                  [attr.data-c]="cor(conversa)"
                  aria-hidden="true"
                >
                  @if (conversa.tipo === 'individual') {
                    {{ iniciais(conversa.titulo) }}
                  } @else {
                    <co-i [nome]="icone(conversa)" />
                  }
                </span>
                <span class="conv-name"
                  ><span>{{ conversa.titulo }}</span></span
                >
                <span class="conv-time">{{ quando(conversa.ultima_mensagem_em) }}</span>
                <span class="conv-prev"
                  ><span>{{ resumo(conversa) }}</span></span
                >
                <span class="conv-side">
                  <span class="pin" title="Fixada"><co-i nome="pin" tam="sm" /></span>
                  @if (conversa.nao_lidas > 0) {
                    <b class="badge" [attr.aria-label]="conversa.nao_lidas + ' não lidas'">{{
                      conversa.nao_lidas
                    }}</b>
                  }
                </span>
              </a>
            }
          }
          @if (recentes().length) {
            <div class="conv-sec">Recentes</div>
            @for (conversa of recentes(); track conversa.id) {
              <a
                class="conv"
                [class.unread]="conversa.nao_lidas > 0"
                [routerLink]="['/conversas', conversa.id]"
                routerLinkActive="ativo"
              >
                <span
                  class="avatar"
                  [class.grp]="conversa.tipo !== 'individual'"
                  [attr.data-c]="cor(conversa)"
                  aria-hidden="true"
                >
                  @if (conversa.tipo === 'individual') {
                    {{ iniciais(conversa.titulo) }}
                  } @else {
                    <co-i [nome]="icone(conversa)" />
                  }
                </span>
                <span class="conv-name"
                  ><span>{{ conversa.titulo }}</span></span
                >
                <span class="conv-time">{{ quando(conversa.ultima_mensagem_em) }}</span>
                <span class="conv-prev"
                  ><span>{{ resumo(conversa) }}</span></span
                >
                <span class="conv-side">
                  @if (conversa.silenciada) {
                    <span class="pin" title="Silenciada"><co-i nome="moon" tam="sm" /></span>
                  }
                  @if (conversa.nao_lidas > 0) {
                    <b class="badge" [attr.aria-label]="conversa.nao_lidas + ' não lidas'">{{
                      conversa.nao_lidas
                    }}</b>
                  }
                </span>
              </a>
            }
          }
        }
      </div>
    </section>

    <router-outlet />

    @if (nova()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Nova conversa</h2>
              <p>Mensagem individual com alguém da equipe.</p>
            </div>
            <button class="icon-btn" type="button" aria-label="Fechar" (click)="fecharNova()">
              <co-i nome="x" />
            </button>
          </div>

          <div class="dlg-b">
            @if (podeCriarGrupo()) {
              <div class="field">
                <label for="nome-do-grupo"
                  >Nome do grupo (deixe vazio para conversa individual)</label
                >
                <input
                  id="nome-do-grupo"
                  type="text"
                  name="nomeDoGrupo"
                  [(ngModel)]="nomeDoGrupo"
                />
              </div>
            }
            <div class="field">
              <span class="lab">{{ podeCriarGrupo() ? 'Quem participa' : 'Com quem' }}</span>
              <div class="pick">
                @for (pessoa of equipe(); track pessoa.id) {
                  <button
                    type="button"
                    [attr.aria-pressed]="escolhidos().includes(pessoa.id)"
                    (click)="alternar(pessoa.id)"
                  >
                    <span
                      class="avatar sm"
                      [attr.data-c]="corDoNome(pessoa.nome)"
                      aria-hidden="true"
                      >{{ iniciais(pessoa.nome) }}</span
                    >
                    <span class="lbl2">
                      <b>{{ pessoa.nome }}</b>
                      <small class="muted">{{ pessoa.email }}</small>
                    </span>
                    @if (escolhidos().includes(pessoa.id)) {
                      <co-i nome="check" tam="sm" />
                    }
                  </button>
                }
              </div>
            </div>
            @if (erroDaNova()) {
              <p class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erroDaNova() }}</p>
            }
          </div>

          <div class="dlg-f">
            <button class="btn" type="button" (click)="fecharNova()">Cancelar</button>
            <button
              class="btn primary"
              type="button"
              [disabled]="escolhidos().length === 0 || salvando()"
              (click)="criar()"
            >
              <co-i nome="chat" tam="sm" />Abrir conversa
            </button>
          </div>
        </div>
      </dialog>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
  `,
})
export class Conversas {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);
  private readonly tempoReal = inject(TempoReal);
  private readonly router = inject(Router);

  protected readonly filtros = FILTROS;
  protected readonly conversas = signal<Conversa[]>([]);
  protected readonly carregando = signal(true);
  protected readonly erro = signal<string | null>(null);
  protected readonly busca = signal('');
  protected readonly filtro = signal<Filtro>('todas');

  protected readonly nova = signal(false);
  protected readonly nomeDoGrupo = signal('');
  protected readonly escolhidos = signal<number[]>([]);
  protected readonly equipe = signal<UsuarioResumo[]>([]);
  protected readonly salvando = signal(false);
  protected readonly erroDaNova = signal<string | null>(null);

  protected readonly podeCriarGrupo = computed(() => this.sessao.pode('conversas.criar_grupo'));
  protected readonly fixadas = computed(() => this.conversas().filter((c) => c.fixada));
  protected readonly recentes = computed(() => this.conversas().filter((c) => !c.fixada));

  private atraso?: ReturnType<typeof setTimeout>;

  constructor() {
    this.tempoReal.ligar();
    this.tempoReal.ao('mensagem.nova', () => void this.carregar(false));
    this.tempoReal.ao('conversa.atualizada', () => void this.carregar(false));
    void this.carregar();
  }

  protected iniciais(nome: string): string {
    return iniciais(nome);
  }

  protected corDoNome(nome: string): number {
    return corDoAvatar(nome);
  }

  protected icone(conversa: Conversa): string {
    return conversa.tipo === 'individual' ? 'user' : AVATAR_DO_TIPO[conversa.tipo].icone;
  }

  protected cor(conversa: Conversa): number {
    return conversa.tipo === 'individual'
      ? corDoAvatar(conversa.titulo)
      : AVATAR_DO_TIPO[conversa.tipo].cor;
  }

  protected resumo(conversa: Conversa): string {
    if (conversa.resumo_da_ultima) {
      return conversa.resumo_da_ultima;
    }
    return conversa.tipo === 'canal' ? 'Só a direção publica' : 'Nenhuma mensagem ainda';
  }

  protected quando(iso: string | null): string {
    return iso ? quandoCurto(iso) : '';
  }

  protected trocarFiltro(filtro: Filtro): void {
    this.filtro.set(filtro);
    void this.carregar();
  }

  protected recarregarComAtraso(): void {
    clearTimeout(this.atraso);
    this.atraso = setTimeout(() => void this.carregar(), 300);
  }

  private async carregar(mostrarCarregando = true): Promise<void> {
    if (mostrarCarregando) {
      this.carregando.set(true);
    }
    const parametros = new URLSearchParams();
    if (this.busca().trim()) {
      parametros.set('q', this.busca().trim());
    }
    if (this.filtro() === 'nao_lidas') {
      parametros.set('nao_lidas', 'true');
    } else if (this.filtro() !== 'todas') {
      parametros.set('tipo', this.filtro() as TipoConversa);
    }
    const consulta = parametros.toString();

    try {
      this.conversas.set(
        await firstValueFrom(
          this.api.get<Conversa[]>(`/conversas${consulta ? '?' + consulta : ''}`),
        ),
      );
      this.erro.set(null);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui carregar.');
    } finally {
      this.carregando.set(false);
    }
  }

  protected async abrirNova(): Promise<void> {
    this.nova.set(true);
    this.erroDaNova.set(null);
    if (this.equipe().length === 0) {
      try {
        const equipe = await firstValueFrom(this.api.get<UsuarioResumo[]>('/usuarios/equipe'));
        this.equipe.set(equipe.filter((pessoa) => pessoa.id !== this.sessao.usuario()?.id));
      } catch {
        this.erroDaNova.set('Não consegui carregar a equipe da escola.');
      }
    }
  }

  protected fecharNova(): void {
    this.nova.set(false);
    this.nomeDoGrupo.set('');
    this.escolhidos.set([]);
  }

  protected alternar(id: number): void {
    const grupo = this.podeCriarGrupo() && this.nomeDoGrupo().trim().length > 0;
    this.escolhidos.update((atuais) => {
      if (atuais.includes(id)) {
        return atuais.filter((outro) => outro !== id);
      }
      return grupo ? [...atuais, id] : [id];
    });
  }

  protected async criar(): Promise<void> {
    this.salvando.set(true);
    const nome = this.nomeDoGrupo().trim();
    const grupo = this.podeCriarGrupo() && nome.length > 0;
    try {
      const conversa = await firstValueFrom(
        this.api.post<Conversa>('/conversas', {
          tipo: grupo ? 'grupo' : 'individual',
          nome: grupo ? nome : null,
          membros: this.escolhidos(),
        }),
      );
      this.fecharNova();
      await this.carregar(false);
      await this.router.navigate(['/conversas', conversa.id]);
    } catch (erro) {
      this.erroDaNova.set(
        erro instanceof ErroDeApi ? erro.message : 'Não consegui abrir a conversa.',
      );
    } finally {
      this.salvando.set(false);
    }
  }
}
