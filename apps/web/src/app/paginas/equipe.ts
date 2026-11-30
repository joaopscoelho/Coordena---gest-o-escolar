import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { corDoAvatar, iniciais, quando } from '../nucleo/formato';
import { Icone } from '../ui/icone';
import { NOME_DO_PERFIL, Perfil, Turma, UsuarioResumo } from '../nucleo/modelos';

const PERFIS: Perfil[] = ['direcao', 'especialista', 'secretaria', 'professor'];

@Component({
  selector: 'co-equipe',
  imports: [FormsModule, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in" style="max-width: 900px">
          <div class="page-head">
            <div>
              <h1 class="view-title">Equipe</h1>
              <p class="sub">
                Quem entra pela primeira vez fica aguardando. Aqui você define o perfil e, para
                professores, as turmas que a pessoa enxerga.
              </p>
            </div>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }
          @if (sucesso()) {
            <div class="okbox" role="status"><co-i nome="check" tam="sm" />{{ sucesso() }}</div>
          }

          <section class="panel">
            <div class="panel-h">
              <div>
                <h2>Aguardando liberação</h2>
                <p>O acesso só começa quando a direção define o perfil.</p>
              </div>
              @if (pendentes().length) {
                <span class="st warning"
                  ><co-i nome="alert" />{{ pendentes().length }} na fila</span
                >
              }
            </div>
            <div class="panel-b">
              @if (pendentes().length === 0) {
                <p class="muted" style="margin: 0">Ninguém na fila.</p>
              } @else {
                @for (pessoa of pendentes(); track pessoa.id) {
                  <div class="panel" style="margin-bottom: 12px">
                    <div class="panel-h">
                      <div>
                        <h2>{{ pessoa.nome }}</h2>
                        <p>{{ pessoa.email }} · entrou {{ quando(pessoa.criado_em) }}</p>
                      </div>
                    </div>
                    <div class="panel-b">
                      <div class="field">
                        <label [attr.for]="'perfil-' + pessoa.id">Perfil</label>
                        <select
                          [attr.id]="'perfil-' + pessoa.id"
                          [ngModel]="escolhas()[pessoa.id]?.perfil ?? 'professor'"
                          (ngModelChange)="definirPerfil(pessoa.id, $event)"
                          [name]="'perfil-' + pessoa.id"
                        >
                          @for (perfil of perfis; track perfil) {
                            <option [value]="perfil">{{ nomeDoPerfil(perfil) }}</option>
                          }
                        </select>
                      </div>

                      @if ((escolhas()[pessoa.id]?.perfil ?? 'professor') === 'professor') {
                        <div class="field">
                          <span class="lab">Turmas em que leciona</span>
                          @if (turmas().length === 0) {
                            <p class="muted small">
                              Cadastre as turmas antes de liberar professores.
                            </p>
                          }
                          @for (turma of turmas(); track turma.id) {
                            <label class="check">
                              <input
                                type="checkbox"
                                [checked]="estaMarcada(pessoa.id, turma.id)"
                                (change)="alternarTurma(pessoa.id, turma.id)"
                              />
                              <span>{{ turma.nome_exibicao }}</span>
                            </label>
                          }
                        </div>
                      }

                      <div class="toolbar" style="margin-top: 10px">
                        <button
                          class="btn primary"
                          type="button"
                          (click)="liberar(pessoa)"
                          [disabled]="salvando() === pessoa.id"
                        >
                          <co-i nome="check" tam="sm" />{{
                            salvando() === pessoa.id ? 'Liberando…' : 'Liberar acesso'
                          }}
                        </button>
                        <button class="btn" type="button" (click)="recusar(pessoa)">
                          Desativar
                        </button>
                      </div>
                    </div>
                  </div>
                }
              }
            </div>
          </section>

          <section class="panel">
            <div class="panel-h">
              <div><h2>Quem já tem acesso</h2></div>
            </div>
            @if (ativos().length === 0) {
              <p class="empty-list">Ninguém liberado ainda.</p>
            } @else {
              @for (pessoa of ativos(); track pessoa.id) {
                <div class="nrow">
                  <span class="avatar sm" [attr.data-c]="cor(pessoa.nome)" aria-hidden="true">{{
                    sigla(pessoa.nome)
                  }}</span>
                  <span>
                    <b>{{ pessoa.nome }}</b>
                    <small
                      >{{ nomeDoPerfil(pessoa.perfil) }}
                      @if (pessoa.atribuicoes.length) {
                        · {{ nomesDasTurmas(pessoa) }}
                      }
                    </small>
                  </span>
                  <span class="conv-side">
                    @if (!pessoa.tem_senha) {
                      <span class="st warning"><co-i nome="lock" />Sem senha</span>
                    }
                    <span class="when">último acesso {{ quando(pessoa.ultimo_acesso_em) }}</span>
                    <button class="btn sm" type="button" (click)="abrirSenha(pessoa)">
                      {{ pessoa.tem_senha ? 'Trocar senha' : 'Definir senha' }}
                    </button>
                  </span>
                </div>
              }
            }
          </section>
        </div>
      </div>
    </section>

    @if (pessoaDaSenha(); as pessoa) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Senha de {{ pessoa.nome }}</h2>
              <p>
                Combine a senha com a pessoa e peça que ela troque em Minha conta. Definir a senha
                encerra as sessões abertas dela.
              </p>
            </div>
            <button class="icon-btn" type="button" aria-label="Fechar" (click)="fecharSenha()">
              <co-i nome="x" />
            </button>
          </div>
          <form class="dlg-b" (ngSubmit)="salvarSenha()">
            <div class="field">
              <label for="senha-da-equipe">Senha nova</label>
              <input
                id="senha-da-equipe"
                type="text"
                name="senhaDaEquipe"
                autocomplete="off"
                [(ngModel)]="senhaNova"
              />
              <p class="muted small">
                Pelo menos 10 caracteres, sem o nome nem o e-mail da pessoa.
              </p>
            </div>
            @if (erroDaSenha()) {
              <div class="warnbox" role="alert">
                <co-i nome="alert" tam="sm" /><span>{{ erroDaSenha() }}</span>
              </div>
            }
          </form>
          <div class="dlg-f">
            <button class="btn" type="button" (click)="fecharSenha()">Cancelar</button>
            <button
              class="btn primary"
              type="button"
              [disabled]="!senhaNova() || salvandoSenha()"
              (click)="salvarSenha()"
            >
              <co-i nome="lock" tam="sm" />{{ salvandoSenha() ? 'Salvando…' : 'Definir senha' }}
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
export class Equipe {
  private readonly api = inject(Api);

  protected readonly perfis = PERFIS;
  protected readonly pendentes = signal<UsuarioResumo[]>([]);
  protected readonly ativos = signal<UsuarioResumo[]>([]);
  protected readonly turmas = signal<Turma[]>([]);
  protected readonly erro = signal<string | null>(null);
  protected readonly sucesso = signal<string | null>(null);
  protected readonly salvando = signal<number | null>(null);
  protected readonly pessoaDaSenha = signal<UsuarioResumo | null>(null);
  protected readonly senhaNova = signal('');
  protected readonly salvandoSenha = signal(false);
  protected readonly erroDaSenha = signal<string | null>(null);
  protected readonly escolhas = signal<Record<number, { perfil: Perfil; turmas: number[] }>>({});

  constructor() {
    void this.carregar();
  }

  private async carregar(): Promise<void> {
    try {
      const [pendentes, todos, turmas] = await Promise.all([
        firstValueFrom(this.api.get<UsuarioResumo[]>('/usuarios/pendentes')),
        firstValueFrom(this.api.get<UsuarioResumo[]>('/usuarios')),
        firstValueFrom(this.api.get<Turma[]>('/turmas')),
      ]);
      this.pendentes.set(pendentes);
      this.ativos.set(todos.filter((pessoa) => pessoa.perfil !== 'pendente'));
      this.turmas.set(turmas);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui carregar a equipe.');
    }
  }

  protected nomeDoPerfil(perfil: Perfil): string {
    return NOME_DO_PERFIL[perfil];
  }

  protected abrirSenha(pessoa: UsuarioResumo): void {
    this.pessoaDaSenha.set(pessoa);
    this.senhaNova.set('');
    this.erroDaSenha.set(null);
  }

  protected fecharSenha(): void {
    this.pessoaDaSenha.set(null);
    this.senhaNova.set('');
  }

  protected async salvarSenha(): Promise<void> {
    const pessoa = this.pessoaDaSenha();
    if (!pessoa || !this.senhaNova() || this.salvandoSenha()) {
      return;
    }
    this.salvandoSenha.set(true);
    this.erroDaSenha.set(null);
    try {
      const resposta = await firstValueFrom(
        this.api.post<{ mensagem: string }>(`/usuarios/${pessoa.id}/senha`, {
          senha_nova: this.senhaNova(),
        }),
      );
      this.fecharSenha();
      this.sucesso.set(resposta.mensagem);
      await this.carregar();
    } catch (erro) {
      this.erroDaSenha.set(
        erro instanceof ErroDeApi ? erro.message : 'Não consegui definir a senha.',
      );
    } finally {
      this.salvandoSenha.set(false);
    }
  }

  protected quando(iso: string | null): string {
    return iso ? quando(iso) : 'nunca';
  }

  protected sigla(nome: string): string {
    return iniciais(nome);
  }

  protected cor(nome: string): number {
    return corDoAvatar(nome);
  }

  protected nomesDasTurmas(pessoa: UsuarioResumo): string {
    return pessoa.atribuicoes.map((item) => item.turma.nome_exibicao).join(', ');
  }

  protected estaMarcada(usuarioId: number, turmaId: number): boolean {
    return (this.escolhas()[usuarioId]?.turmas ?? []).includes(turmaId);
  }

  protected definirPerfil(usuarioId: number, perfil: Perfil): void {
    this.escolhas.update((atual) => ({
      ...atual,
      [usuarioId]: { perfil, turmas: atual[usuarioId]?.turmas ?? [] },
    }));
  }

  protected alternarTurma(usuarioId: number, turmaId: number): void {
    this.escolhas.update((atual) => {
      const escolha = atual[usuarioId] ?? { perfil: 'professor' as Perfil, turmas: [] };
      const turmas = escolha.turmas.includes(turmaId)
        ? escolha.turmas.filter((id) => id !== turmaId)
        : [...escolha.turmas, turmaId];
      return { ...atual, [usuarioId]: { ...escolha, turmas } };
    });
  }

  async liberar(pessoa: UsuarioResumo): Promise<void> {
    const escolha = this.escolhas()[pessoa.id] ?? { perfil: 'professor' as Perfil, turmas: [] };
    this.salvando.set(pessoa.id);
    this.erro.set(null);
    this.sucesso.set(null);
    try {
      const atualizado = await firstValueFrom(
        this.api.patch<UsuarioResumo>(`/usuarios/${pessoa.id}`, {
          perfil: escolha.perfil,
          turmas: escolha.turmas.map((turma_id) => ({ turma_id, disciplina: '' })),
        }),
      );
      this.pendentes.update((lista) => lista.filter((item) => item.id !== pessoa.id));
      this.ativos.update((lista) => [atualizado, ...lista]);
      this.sucesso.set(`${atualizado.nome} já pode usar o Coordena.`);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui liberar o acesso.');
    } finally {
      this.salvando.set(null);
    }
  }

  async recusar(pessoa: UsuarioResumo): Promise<void> {
    this.erro.set(null);
    try {
      await firstValueFrom(this.api.patch(`/usuarios/${pessoa.id}`, { ativo: false }));
      this.pendentes.update((lista) => lista.filter((item) => item.id !== pessoa.id));
      this.sucesso.set(`${pessoa.nome} ficou sem acesso.`);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui desativar.');
    }
  }
}
