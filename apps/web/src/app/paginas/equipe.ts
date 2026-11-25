import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { desdeQuando } from '../nucleo/formato';
import { NOME_DO_PERFIL, Perfil, Turma, UsuarioResumo } from '../nucleo/modelos';

const PERFIS: Perfil[] = ['direcao', 'especialista', 'secretaria', 'professor'];

@Component({
  selector: 'co-equipe',
  imports: [FormsModule],
  template: `
    <h1>Equipe</h1>
    <p class="ajuda">
      Quem entra pela primeira vez fica aguardando: aqui você define o perfil e, para professores,
      as turmas que a pessoa enxerga.
    </p>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }
    @if (sucesso()) {
      <p class="aviso sucesso" role="status">{{ sucesso() }}</p>
    }

    <h2 class="titulo-da-secao">
      Aguardando liberação
      @if (pendentes().length) {
        <span class="etiqueta atencao">{{ pendentes().length }}</span>
      }
    </h2>

    @if (pendentes().length === 0) {
      <p class="vazio">Ninguém na fila.</p>
    } @else {
      <ul class="lista">
        @for (pessoa of pendentes(); track pessoa.id) {
          <li class="cartao">
            <h3>{{ pessoa.nome }}</h3>
            <p class="detalhe">{{ pessoa.email }} · entrou {{ quando(pessoa.criado_em) }}</p>

            <div class="campo">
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
              <fieldset>
                <legend>Turmas em que leciona</legend>
                @if (turmas().length === 0) {
                  <p class="ajuda">Cadastre as turmas antes de liberar professores.</p>
                }
                @for (turma of turmas(); track turma.id) {
                  <label class="turma">
                    <input
                      type="checkbox"
                      [checked]="estaMarcada(pessoa.id, turma.id)"
                      (change)="alternarTurma(pessoa.id, turma.id)"
                    />
                    <span>{{ turma.nome_exibicao }}</span>
                  </label>
                }
              </fieldset>
            }

            <div class="acoes">
              <button type="button" (click)="liberar(pessoa)" [disabled]="salvando() === pessoa.id">
                {{ salvando() === pessoa.id ? 'Liberando…' : 'Liberar acesso' }}
              </button>
              <button type="button" class="perigo" (click)="recusar(pessoa)">Desativar</button>
            </div>
          </li>
        }
      </ul>
    }

    <h2 class="titulo-da-secao">Quem já tem acesso</h2>
    @if (ativos().length === 0) {
      <p class="vazio">Ninguém liberado ainda.</p>
    } @else {
      <ul class="lista">
        @for (pessoa of ativos(); track pessoa.id) {
          <li class="cartao pessoa">
            <div>
              <h3>{{ pessoa.nome }}</h3>
              <p class="detalhe">
                {{ nomeDoPerfil(pessoa.perfil) }}
                @if (pessoa.atribuicoes.length) {
                  · {{ nomesDasTurmas(pessoa) }}
                }
              </p>
              <p class="detalhe">último acesso {{ quando(pessoa.ultimo_acesso_em) }}</p>
            </div>
          </li>
        }
      </ul>
    }
  `,
  styles: `
    .titulo-da-secao {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      margin: 1.5rem 0 0.75rem;
    }

    .detalhe {
      margin: 0 0 0.2rem;
      font-size: 0.82rem;
      color: var(--texto-suave);
    }

    fieldset {
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      margin: 0 0 1rem;
      padding: 0.6rem 0.9rem 0.9rem;
    }

    legend {
      font-size: 0.8rem;
      font-weight: 700;
      color: var(--texto-suave);
      padding-inline: 0.3rem;
    }

    label.turma {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-weight: 500;
      color: var(--texto);
      margin-bottom: 0.35rem;
    }

    label.turma input {
      width: auto;
      min-height: auto;
      accent-color: var(--primaria);
    }

    .acoes {
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-top: 0.5rem;
    }

    .pessoa h3 {
      margin-bottom: 0.15rem;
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

  protected quando(iso: string | null): string {
    return desdeQuando(iso);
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
