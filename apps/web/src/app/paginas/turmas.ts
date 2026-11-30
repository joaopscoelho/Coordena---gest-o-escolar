import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { Aluno, Turma } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

@Component({
  selector: 'co-turmas',
  imports: [FormsModule, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in" style="max-width: 900px">
          <div class="page-head">
            <div>
              <h1 class="view-title">Turmas</h1>
              <p class="sub">
                @if (podeGerir()) {
                  Cole o código da turma como ele vem da planilha; o Coordena separa série, etapa e
                  código.
                } @else {
                  Estas são as turmas em que você leciona.
                }
              </p>
            </div>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }
          @if (sucesso()) {
            <div class="okbox" role="status"><co-i nome="check" tam="sm" />{{ sucesso() }}</div>
          }

          @if (podeGerir()) {
            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Cadastrar turma</h2>
                  <p>O número depois do traço é o código da turma na SEE-MG.</p>
                </div>
              </div>
              <form class="panel-b" (ngSubmit)="cadastrar()">
                <div class="field">
                  <label for="codigo">Turma</label>
                  <input
                    id="codigo"
                    type="text"
                    name="codigo"
                    [(ngModel)]="codigo"
                    placeholder="1º EM REG 5 - 2079510"
                    autocomplete="off"
                  />
                </div>
                <div class="toolbar" style="margin-top: 10px">
                  <button
                    class="btn primary"
                    type="submit"
                    [disabled]="salvando() || !codigo().trim()"
                  >
                    <co-i nome="plus" tam="sm" />{{
                      salvando() ? 'Cadastrando…' : 'Cadastrar turma'
                    }}
                  </button>
                </div>
              </form>
            </section>
          }

          <section class="panel">
            <div class="panel-h">
              <div><h2>Turmas da escola</h2></div>
            </div>
            @if (carregando()) {
              <p class="empty-list">Carregando as turmas…</p>
            } @else if (turmas().length === 0) {
              <p class="empty-list">Nenhuma turma cadastrada ainda.</p>
            } @else {
              @for (turma of turmas(); track turma.id) {
                <button class="drow" type="button" (click)="alternarAlunos(turma)">
                  <span class="avatar sm grp" data-c="5" aria-hidden="true"
                    ><co-i nome="book"
                  /></span>
                  <span class="dn">
                    <b>{{ turma.nome_exibicao }}</b>
                    <small
                      >código {{ turma.codigo_externo }} · {{ turma.ano_letivo }}
                      @if (turma.total_de_alunos !== null) {
                        · {{ turma.total_de_alunos }} alunos
                      }
                    </small>
                  </span>
                  <span class="role">{{
                    turmaAberta() === turma.id ? 'Fechar' : 'Ver alunos'
                  }}</span>
                </button>
                @if (turmaAberta() === turma.id) {
                  <div class="panel-b">
                    @if (alunos().length === 0) {
                      <p class="muted" style="margin: 0">
                        Nenhum aluno nesta turma. Os alunos entram pela planilha de frequência.
                      </p>
                    } @else {
                      <div class="tbl-wrap">
                        <table class="tbl">
                          <thead>
                            <tr>
                              <th>Aluno</th>
                              <th>Matrícula</th>
                              <th>Pé-de-Meia</th>
                            </tr>
                          </thead>
                          <tbody>
                            @for (aluno of alunos(); track aluno.id) {
                              <tr>
                                <td>{{ aluno.nome }}</td>
                                <td class="num">{{ aluno.matricula }}</td>
                                <td>
                                  @if (aluno.participa_pe_de_meia) {
                                    <span class="st info"><co-i nome="check" />Participa</span>
                                  } @else {
                                    <span class="muted">—</span>
                                  }
                                </td>
                              </tr>
                            }
                          </tbody>
                        </table>
                      </div>
                    }
                  </div>
                }
              }
            }
          </section>
        </div>
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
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
