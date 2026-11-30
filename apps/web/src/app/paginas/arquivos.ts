import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { corDoAvatar, iniciais, quando, quandoCurto } from '../nucleo/formato';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

type TipoDeArquivo = 'pasta' | 'documento' | 'planilha' | 'pdf' | 'apresentacao' | 'outro';
type Papel = 'leitor' | 'editor';

interface ItemDaPasta {
  id: number;
  nome: string;
  tipo: TipoDeArquivo;
  papel: Papel | null;
  itens: number | null;
  atualizado_por: string | null;
  atualizado_em: string | null;
  pedido_pendente: boolean;
}

interface Pessoa {
  id: number;
  nome: string;
  email: string;
  perfil: string;
}

interface ConteudoDaPasta {
  pasta: { id: number; nome: string };
  caminho: { id: number; nome: string }[];
  papel: Papel | null;
  itens: ItemDaPasta[];
  acessos: { pessoa: Pessoa; papel: Papel | null; parcial: boolean }[];
  administradores: Pessoa[];
}

interface PedidoDeAcesso {
  id: number;
  arquivo_id: number;
  arquivo_nome: string;
  caminho: string;
  solicitante: Pessoa;
  criado_em: string;
}

interface EstadoDoDrive {
  conectado: boolean;
  conta: string | null;
  explicacao: string;
}

/** Sigla e cor do quadradinho de cada tipo, como no Drive. */
const SELO: Record<TipoDeArquivo, string> = {
  pasta: '',
  documento: 'DOC',
  planilha: 'XLS',
  pdf: 'PDF',
  apresentacao: 'PPT',
  outro: 'ARQ',
};

const CLASSE_DO_SELO: Record<TipoDeArquivo, string> = {
  pasta: 'folder',
  documento: 'doc',
  planilha: 'sheet',
  pdf: 'pdf',
  apresentacao: 'slides',
  outro: 'file',
};

@Component({
  selector: 'co-arquivos',
  imports: [Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <h1 class="view-title">Arquivos</h1>
              <p class="sub">
                <span class="scope"
                  ><co-i nome="folder" tam="sm" />Drive compartilhado da escola</span
                >
                @if (estado()?.conectado) {
                  <span>Conectado como {{ estado()?.conta }}</span>
                } @else {
                  <span>Sincronização com o Google Drive ainda não ligada</span>
                }
              </p>
            </div>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }
          @if (recado()) {
            <div class="okbox" role="status"><co-i nome="check" tam="sm" />{{ recado() }}</div>
          }

          @if (pedidos().length) {
            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Pedidos de acesso esperando você</h2>
                  <p>Liberar dá leitura à pessoa, igual ao compartilhamento do Drive.</p>
                </div>
                <span class="st warning"><co-i nome="unlock" />{{ pedidos().length }}</span>
              </div>
              @for (pedido of pedidos(); track pedido.id) {
                <div class="nrow">
                  <span
                    class="avatar sm"
                    [attr.data-c]="cor(pedido.solicitante.nome)"
                    aria-hidden="true"
                    >{{ sigla(pedido.solicitante.nome) }}</span
                  >
                  <span>
                    <b>{{ pedido.solicitante.nome }} pediu acesso a “{{ pedido.arquivo_nome }}”</b>
                    <small>{{ pedido.caminho }} · {{ quandoFoi(pedido.criado_em) }}</small>
                  </span>
                  <button
                    class="btn sm primary"
                    type="button"
                    [disabled]="liberando() === pedido.id"
                    (click)="liberar(pedido)"
                  >
                    <co-i nome="unlock" tam="sm" />Liberar acesso
                  </button>
                </div>
              }
            </section>
          }

          <nav class="crumbs" aria-label="Caminho">
            @for (passo of caminho(); track passo.id; let ultimo = $last) {
              @if (ultimo) {
                <span class="cur">{{ passo.nome }}</span>
              } @else {
                <button type="button" (click)="abrir(passo.id)">{{ passo.nome }}</button>
                <co-i nome="right" tam="sm" />
              }
            }
          </nav>

          <section class="panel">
            @if (carregando()) {
              <p class="empty-list">Carregando…</p>
            } @else if (conteudo()?.itens?.length === 0) {
              <p class="empty-list">Esta pasta está vazia para você.</p>
            } @else {
              @for (item of conteudo()?.itens ?? []; track item.id) {
                <div class="drow" [class.locked]="!item.papel">
                  @if (item.tipo === 'pasta') {
                    <span class="ficon folder" aria-hidden="true"><co-i nome="folder" /></span>
                  } @else {
                    <span
                      class="ficon"
                      [class]="'ficon ' + classeDoSelo(item)"
                      aria-hidden="true"
                      >{{ selo(item) }}</span
                    >
                  }

                  <span class="dn">
                    @if (item.papel && item.tipo === 'pasta') {
                      <button class="nome-da-pasta" type="button" (click)="abrir(item.id)">
                        {{ item.nome }}
                      </button>
                    } @else {
                      <b>{{ item.nome }}</b>
                    }
                    <small>
                      @if (item.tipo === 'pasta') {
                        @if (item.itens !== null) {
                          {{ item.itens }} {{ item.itens === 1 ? 'item' : 'itens' }}
                        } @else {
                          pasta restrita
                        }
                      } @else if (item.atualizado_por) {
                        Editado por {{ item.atualizado_por }} ·
                        {{ dataDoItem(item.atualizado_em) }}
                      }
                    </small>
                  </span>

                  <span class="acoes">
                    @if (item.papel === 'editor') {
                      <span class="role edit">Pode editar</span>
                    } @else if (item.papel === 'leitor') {
                      <span class="role">Só leitura</span>
                    } @else {
                      <span class="role none"><co-i nome="lock" tam="sm" />Sem acesso</span>
                      @if (item.pedido_pendente) {
                        <span class="muted" style="font-size: 12px">Acesso pedido</span>
                      } @else {
                        <button
                          class="btn sm"
                          type="button"
                          [disabled]="pedindo() === item.id"
                          (click)="pedirAcesso(item)"
                        >
                          Pedir acesso
                        </button>
                      }
                    }
                  </span>
                </div>
              }
            }
          </section>

          @if ((conteudo()?.acessos ?? []).length) {
            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Quem tem acesso a “{{ conteudo()?.pasta?.nome }}”</h2>
                  <p>
                    É o compartilhamento da própria pasta. O Coordena só lê essa informação, não
                    decide por conta própria quem entra.
                  </p>
                </div>
              </div>
              <div class="panel-b">
                <ul class="vlist">
                  @for (acesso of conteudo()?.acessos ?? []; track acesso.pessoa.id) {
                    <li style="align-items: center">
                      <span
                        class="avatar xs"
                        [attr.data-c]="cor(acesso.pessoa.nome)"
                        aria-hidden="true"
                        >{{ sigla(acesso.pessoa.nome) }}</span
                      >
                      <span style="flex: 1"
                        >{{ acesso.pessoa.nome }}
                        <span class="muted">· {{ acesso.pessoa.perfil }}</span></span
                      >
                      @if (acesso.papel === 'editor') {
                        <span class="role edit">Pode editar</span>
                      } @else if (acesso.papel === 'leitor') {
                        <span class="role">Só leitura</span>
                      } @else if (acesso.parcial) {
                        <span class="role">Só algumas subpastas</span>
                      } @else {
                        <span class="role none"><co-i nome="lock" tam="sm" />Sem acesso</span>
                      }
                    </li>
                  }
                </ul>
              </div>
            </section>
          }

          <div class="info-strip">
            <co-i nome="info" tam="sm" />
            <span>{{ estado()?.explicacao }}</span>
          </div>
        </div>
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
    }

    .drow {
      cursor: default;
    }

    .drow:hover {
      background: none;
    }

    .nome-da-pasta {
      display: block;
      padding: 0;
      border: 0;
      background: none;
      font: inherit;
      font-size: 14.5px;
      font-weight: 700;
      color: var(--ink);
      text-align: left;
    }

    .nome-da-pasta:hover {
      color: var(--accent-text);
      text-decoration: underline;
    }

    .acoes {
      display: flex;
      gap: 8px;
      align-items: center;
      flex-wrap: wrap;
      justify-content: flex-end;
    }

    .ficon co-i {
      display: contents;
    }
  `,
})
export class Arquivos {
  private readonly api = inject(Api);
  private readonly rota = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly sessao = inject(Sessao);

  protected readonly conteudo = signal<ConteudoDaPasta | null>(null);
  protected readonly estado = signal<EstadoDoDrive | null>(null);
  protected readonly pedidos = signal<PedidoDeAcesso[]>([]);
  protected readonly carregando = signal(true);
  protected readonly erro = signal<string | null>(null);
  protected readonly recado = signal<string | null>(null);
  protected readonly pedindo = signal<number | null>(null);
  protected readonly liberando = signal<number | null>(null);

  protected readonly caminho = computed(() => this.conteudo()?.caminho ?? []);

  constructor() {
    void this.carregarEstado();
    void this.carregarPedidos();

    // A pasta aberta vem da URL, para o voltar do navegador funcionar.
    // queryParamMap já emite o valor atual na inscrição.
    this.rota.queryParamMap.subscribe((parametros) => {
      const pasta = parametros.get('pasta');
      void this.carregar(pasta ? Number(pasta) : null);
    });
  }

  private async carregarEstado(): Promise<void> {
    try {
      this.estado.set(await firstValueFrom(this.api.get<EstadoDoDrive>('/arquivos/estado')));
    } catch {
      // Sem o estado, a tela ainda abre as pastas.
    }
  }

  private async carregarPedidos(): Promise<void> {
    try {
      this.pedidos.set(await firstValueFrom(this.api.get<PedidoDeAcesso[]>('/arquivos/pedidos')));
    } catch {
      this.pedidos.set([]);
    }
  }

  private async carregar(pasta: number | null): Promise<void> {
    this.carregando.set(true);
    try {
      const consulta = pasta ? `?pasta=${pasta}` : '';
      this.conteudo.set(
        await firstValueFrom(this.api.get<ConteudoDaPasta>(`/arquivos${consulta}`)),
      );
      this.erro.set(null);
    } catch (erro) {
      this.erro.set(
        erro instanceof ErroDeApi ? erro.message : 'Não consegui abrir as pastas da escola.',
      );
    } finally {
      this.carregando.set(false);
    }
  }

  protected abrir(pasta: number): void {
    void this.router.navigate([], {
      relativeTo: this.rota,
      queryParams: { pasta },
      queryParamsHandling: 'merge',
    });
  }

  protected selo(item: ItemDaPasta): string {
    return SELO[item.tipo] ?? 'ARQ';
  }

  protected classeDoSelo(item: ItemDaPasta): string {
    return CLASSE_DO_SELO[item.tipo] ?? 'file';
  }

  protected sigla(nome: string): string {
    return iniciais(nome);
  }

  protected cor(nome: string): number {
    return corDoAvatar(nome);
  }

  protected quandoFoi(iso: string | null): string {
    return iso ? quando(iso) : '';
  }

  /** Nas linhas de arquivo, a hora só interessa no que mudou hoje. */
  protected dataDoItem(iso: string | null): string {
    return iso ? quandoCurto(iso) : '';
  }

  protected async pedirAcesso(item: ItemDaPasta): Promise<void> {
    this.pedindo.set(item.id);
    this.recado.set(null);
    try {
      const resposta = await firstValueFrom(
        this.api.post<{ mensagem: string }>(`/arquivos/${item.id}/pedido-de-acesso`, {}),
      );
      this.recado.set(resposta.mensagem);
      await this.carregar(this.conteudo()?.pasta?.id ?? null);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui enviar o pedido.');
    } finally {
      this.pedindo.set(null);
    }
  }

  protected async liberar(pedido: PedidoDeAcesso): Promise<void> {
    this.liberando.set(pedido.id);
    try {
      const resposta = await firstValueFrom(
        this.api.post<{ mensagem: string }>(`/arquivos/pedidos/${pedido.id}/liberar`, {}),
      );
      this.recado.set(resposta.mensagem);
      await this.carregarPedidos();
      await this.carregar(this.conteudo()?.pasta?.id ?? null);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui liberar o acesso.');
    } finally {
      this.liberando.set(null);
    }
  }
}
