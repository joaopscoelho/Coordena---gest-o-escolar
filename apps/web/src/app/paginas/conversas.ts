import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { desdeQuando, iniciais } from '../nucleo/formato';
import { Conversa, TipoConversa, UsuarioResumo } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { TempoReal } from '../nucleo/tempo-real';

type Filtro = 'todas' | 'nao_lidas' | 'turma' | 'individual';

const FILTROS: { valor: Filtro; rotulo: string }[] = [
  { valor: 'todas', rotulo: 'Todas' },
  { valor: 'nao_lidas', rotulo: 'Não lidas' },
  { valor: 'turma', rotulo: 'Turmas' },
  { valor: 'individual', rotulo: 'Pessoas' },
];

@Component({
  selector: 'co-conversas',
  imports: [FormsModule, RouterLink],
  template: `
    <header class="topo">
      <h1>Conversas</h1>
      @if (podeCriarGrupo()) {
        <button type="button" class="discreto" (click)="abrirNovoGrupo()">+ Grupo</button>
      }
    </header>

    <input
      type="search"
      name="busca"
      placeholder="Buscar conversa"
      [(ngModel)]="busca"
      (ngModelChange)="recarregarComAtraso()"
      aria-label="Buscar conversa"
    />

    <div class="filtros" role="tablist">
      @for (filtro of filtros; track filtro.valor) {
        <button
          type="button"
          role="tab"
          [attr.aria-selected]="this.filtro() === filtro.valor"
          [class.ativo]="this.filtro() === filtro.valor"
          (click)="trocarFiltro(filtro.valor)"
        >
          {{ filtro.rotulo }}
        </button>
      }
    </div>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }

    @if (novoGrupo()) {
      <form class="cartao" (ngSubmit)="criarGrupo()">
        <h2>Novo grupo</h2>
        <div class="campo">
          <label for="nome-do-grupo">Nome</label>
          <input id="nome-do-grupo" name="nome" [(ngModel)]="nomeDoGrupo" />
        </div>
        <fieldset>
          <legend>Quem participa</legend>
          @for (pessoa of equipe(); track pessoa.id) {
            <label class="pessoa">
              <input
                type="checkbox"
                [checked]="escolhidos().includes(pessoa.id)"
                (change)="alternar(pessoa.id)"
              />
              <span>{{ pessoa.nome }}</span>
            </label>
          }
        </fieldset>
        <div class="acoes">
          <button type="submit" [disabled]="!nomeDoGrupo().trim() || salvando()">Criar</button>
          <button type="button" class="secundario" (click)="novoGrupo.set(false)">Cancelar</button>
        </div>
      </form>
    }

    @if (carregando()) {
      <p class="vazio">Carregando…</p>
    } @else if (conversas().length === 0) {
      <p class="vazio">
        @if (busca() || filtro() !== 'todas') {
          Nada encontrado com esse filtro.
        } @else {
          Nenhuma conversa ainda.
        }
      </p>
    } @else {
      <ul class="lista">
        @for (conversa of conversas(); track conversa.id) {
          <li>
            <a class="conversa" [routerLink]="['/conversas', conversa.id]">
              <span class="avatar" [class.canal]="conversa.tipo === 'canal'" aria-hidden="true">
                {{ sigla(conversa) }}
              </span>
              <span class="meio">
                <span class="linha-de-cima">
                  <strong>{{ conversa.titulo }}</strong>
                  @if (conversa.fixada) {
                    <span class="marca" title="Fixada" aria-label="Fixada">⌃</span>
                  }
                  @if (conversa.silenciada) {
                    <span class="marca" title="Silenciada" aria-label="Silenciada">◌</span>
                  }
                </span>
                <span class="resumo">{{ conversa.resumo_da_ultima ?? 'Sem mensagens' }}</span>
              </span>
              <span class="direita">
                <span class="quando">{{ quando(conversa.ultima_mensagem_em) }}</span>
                @if (conversa.nao_lidas > 0) {
                  <span class="selo">{{ conversa.nao_lidas }}</span>
                }
              </span>
            </a>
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
    }

    input[type='search'] {
      margin-bottom: 0.6rem;
    }

    .filtros {
      display: flex;
      gap: 0.4rem;
      overflow-x: auto;
      padding-bottom: 0.75rem;
    }

    .filtros button {
      min-height: 36px;
      padding: 0.3rem 0.9rem;
      font-size: 0.85rem;
      background: var(--fundo-suave);
      color: var(--texto-suave);
      border-color: transparent;
      flex: none;
    }

    .filtros button.ativo {
      background: var(--primaria);
      color: var(--primaria-contraste);
    }

    .conversa {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      padding: 0.7rem 0.9rem;
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      text-decoration: none;
      color: var(--texto);
    }

    .avatar {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      flex: none;
      border-radius: 50%;
      background: var(--fundo-suave);
      color: var(--texto-suave);
      font-weight: 700;
      font-size: 0.85rem;
    }

    .avatar.canal {
      background: var(--primaria);
      color: var(--primaria-contraste);
    }

    .meio {
      flex: 1;
      min-width: 0;
      display: grid;
      gap: 0.15rem;
    }

    .linha-de-cima {
      display: flex;
      align-items: center;
      gap: 0.35rem;
    }

    .linha-de-cima strong {
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .marca {
      color: var(--texto-suave);
      font-size: 0.8rem;
    }

    .resumo {
      font-size: 0.85rem;
      color: var(--texto-suave);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .direita {
      display: grid;
      gap: 0.25rem;
      justify-items: end;
      flex: none;
    }

    .quando {
      font-size: 0.72rem;
      color: var(--texto-suave);
    }

    .selo {
      min-width: 22px;
      padding: 0.05rem 0.4rem;
      border-radius: 999px;
      background: var(--primaria);
      color: var(--primaria-contraste);
      font-size: 0.72rem;
      font-weight: 700;
      text-align: center;
    }

    fieldset {
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      margin: 0 0 1rem;
    }

    label.pessoa {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-weight: 500;
      color: var(--texto);
      margin-bottom: 0.3rem;
    }

    label.pessoa input {
      width: auto;
      min-height: auto;
      accent-color: var(--primaria);
    }

    .acoes {
      display: flex;
      gap: 0.6rem;
      flex-wrap: wrap;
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

  protected readonly novoGrupo = signal(false);
  protected readonly nomeDoGrupo = signal('');
  protected readonly escolhidos = signal<number[]>([]);
  protected readonly equipe = signal<UsuarioResumo[]>([]);
  protected readonly salvando = signal(false);

  protected readonly podeCriarGrupo = computed(() => this.sessao.pode('conversas.criar_grupo'));

  private atraso?: ReturnType<typeof setTimeout>;

  constructor() {
    this.tempoReal.ligar();
    this.tempoReal.ao('mensagem.nova', () => void this.carregar(false));
    this.tempoReal.ao('conversa.atualizada', () => void this.carregar(false));
    void this.carregar();
  }

  protected sigla(conversa: Conversa): string {
    return conversa.tipo === 'canal' ? '≡' : iniciais(conversa.titulo);
  }

  protected quando(iso: string | null): string {
    return iso ? desdeQuando(iso) : '';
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

  protected async abrirNovoGrupo(): Promise<void> {
    this.novoGrupo.set(true);
    if (this.equipe().length === 0) {
      const equipe = await firstValueFrom(this.api.get<UsuarioResumo[]>('/usuarios'));
      this.equipe.set(equipe.filter((pessoa) => pessoa.id !== this.sessao.usuario()?.id));
    }
  }

  protected alternar(id: number): void {
    this.escolhidos.update((atuais) =>
      atuais.includes(id) ? atuais.filter((outro) => outro !== id) : [...atuais, id],
    );
  }

  protected async criarGrupo(): Promise<void> {
    this.salvando.set(true);
    try {
      const conversa = await firstValueFrom(
        this.api.post<Conversa>('/conversas', {
          tipo: 'grupo',
          nome: this.nomeDoGrupo().trim(),
          membros: this.escolhidos(),
        }),
      );
      this.novoGrupo.set(false);
      this.nomeDoGrupo.set('');
      this.escolhidos.set([]);
      await this.router.navigate(['/conversas', conversa.id]);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui criar o grupo.');
    } finally {
      this.salvando.set(false);
    }
  }
}
