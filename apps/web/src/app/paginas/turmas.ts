import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { Aluno, Turma } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

@Component({
  selector: 'co-turmas',
  imports: [FormsModule],
  template: `
    <h1>Turmas</h1>
    <p class="ajuda">
      @if (podeGerir()) {
        Cole o código da turma como ele vem da planilha; o sistema separa série, etapa e código.
      } @else {
        Estas são as turmas em que você leciona.
      }
    </p>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }
    @if (sucesso()) {
      <p class="aviso sucesso" role="status">{{ sucesso() }}</p>
    }

    @if (podeGerir()) {
      <form class="cartao" (ngSubmit)="cadastrar()">
        <div class="campo">
          <label for="codigo">Turma</label>
          <input
            id="codigo"
            name="codigo"
            [(ngModel)]="codigo"
            placeholder="1º EM REG 5 - 2079510"
            autocomplete="off"
          />
          <p class="ajuda">O número depois do traço é o código da turma na SEE-MG.</p>
        </div>
        <button type="submit" [disabled]="salvando() || !codigo().trim()">
          {{ salvando() ? 'Cadastrando…' : 'Cadastrar turma' }}
        </button>
      </form>
    }

    @if (carregando()) {
      <p class="vazio">Carregando as turmas…</p>
    } @else if (turmas().length === 0) {
      <p class="vazio">Nenhuma turma cadastrada ainda.</p>
    } @else {
      <ul class="lista">
        @for (turma of turmas(); track turma.id) {
          <li class="cartao turma">
            <div>
              <h3>{{ turma.nome_exibicao }}</h3>
              <p class="detalhe">
                código {{ turma.codigo_externo }} · {{ turma.ano_letivo }}
                @if (turma.total_de_alunos !== null) {
                  · {{ turma.total_de_alunos }} aluno(s)
                }
              </p>
            </div>
            <button type="button" class="discreto" (click)="alternarAlunos(turma)">
              {{ turmaAberta() === turma.id ? 'Fechar' : 'Ver alunos' }}
            </button>

            @if (turmaAberta() === turma.id) {
              <div class="alunos">
                @if (alunos().length === 0) {
                  <p class="ajuda">
                    Nenhum aluno nesta turma. Na fase 2 eles entram pela planilha de frequência.
                  </p>
                } @else {
                  <ul>
                    @for (aluno of alunos(); track aluno.id) {
                      <li>
                        <span>{{ aluno.nome }}</span>
                        <span class="matricula">{{ aluno.matricula }}</span>
                        @if (aluno.participa_pe_de_meia) {
                          <span class="etiqueta">Pé-de-Meia</span>
                        }
                      </li>
                    }
                  </ul>
                }
              </div>
            }
          </li>
        }
      </ul>
    }
  `,
  styles: `
    form {
      margin-bottom: 1.25rem;
    }

    .turma {
      display: grid;
      grid-template-columns: 1fr auto;
      align-items: center;
      gap: 0.5rem 1rem;
    }

    .turma h3 {
      margin: 0;
    }

    .detalhe {
      margin: 0;
      font-size: 0.82rem;
      color: var(--texto-suave);
    }

    .alunos {
      grid-column: 1 / -1;
      border-top: 1px solid var(--borda);
      padding-top: 0.75rem;
    }

    .alunos ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.4rem;
    }

    .alunos li {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.92rem;
    }

    .matricula {
      color: var(--texto-suave);
      font-size: 0.8rem;
      margin-left: auto;
    }
  `,
})
export class Turmas {
  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);

  protected readonly turmas = signal<Turma[]>([]);
  protected readonly alunos = signal<Aluno[]>([]);
  protected readonly turmaAberta = signal<number | null>(null);
  protected readonly carregando = signal(true);
  protected readonly salvando = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly sucesso = signal<string | null>(null);
  protected readonly codigo = signal('');

  protected readonly podeGerir = computed(() => this.sessao.pode('turmas.gerir'));

  constructor() {
    void this.carregar();
  }

  private async carregar(): Promise<void> {
    this.carregando.set(true);
    try {
      this.turmas.set(await firstValueFrom(this.api.get<Turma[]>('/turmas')));
    } catch (erro) {
      this.erro.set(this.mensagem(erro));
    } finally {
      this.carregando.set(false);
    }
  }

  async cadastrar(): Promise<void> {
    const texto = this.codigo().trim();
    if (!texto) {
      return;
    }
    this.salvando.set(true);
    this.erro.set(null);
    this.sucesso.set(null);
    try {
      const turma = await firstValueFrom(this.api.post<Turma>('/turmas', { codigo_turma: texto }));
      this.turmas.update((atuais) => [turma, ...atuais]);
      this.sucesso.set(`Turma ${turma.nome_exibicao} cadastrada.`);
      this.codigo.set('');
    } catch (erro) {
      this.erro.set(this.mensagem(erro));
    } finally {
      this.salvando.set(false);
    }
  }

  async alternarAlunos(turma: Turma): Promise<void> {
    if (this.turmaAberta() === turma.id) {
      this.turmaAberta.set(null);
      return;
    }
    this.turmaAberta.set(turma.id);
    this.alunos.set([]);
    try {
      this.alunos.set(await firstValueFrom(this.api.get<Aluno[]>(`/alunos?turma=${turma.id}`)));
    } catch (erro) {
      this.erro.set(this.mensagem(erro));
    }
  }

  private mensagem(erro: unknown): string {
    return erro instanceof ErroDeApi ? erro.message : 'Algo deu errado aqui.';
  }
}
