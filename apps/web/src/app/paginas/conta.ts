import { Component, computed, inject, signal } from '@angular/core';

import { desdeQuando, horaCurta } from '../nucleo/formato';
import { NOME_DO_PERFIL } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

@Component({
  selector: 'co-conta',
  template: `
    <h1>Minha conta</h1>

    @let usuario = sessao.usuario();
    @if (usuario) {
      <section class="cartao">
        <h2>{{ usuario.nome }}</h2>
        <p class="detalhe">{{ usuario.email }}</p>
        <p>
          <span class="etiqueta sucesso">{{ nomeDoPerfil() }}</span>
          <span class="etiqueta">{{ usuario.escola.nome }}</span>
        </p>
        @if (usuario.atribuicoes.length) {
          <p class="detalhe">Turmas: {{ turmas() }}</p>
        }
        <p class="detalhe">Último acesso: {{ quando(usuario.ultimo_acesso_em) }}</p>
        @if (usuario.sessao_expira_em) {
          <p class="detalhe">Esta sessão vale até {{ hora(usuario.sessao_expira_em) }}</p>
        }
      </section>

      <section class="cartao">
        <h2>O que você pode fazer</h2>
        <ul class="capacidades">
          @for (capacidade of usuario.capacidades; track capacidade) {
            <li>{{ capacidade }}</li>
          }
          @if (usuario.capacidades.length === 0) {
            <li class="ajuda">Nada liberado ainda.</li>
          }
        </ul>
      </section>

      <section class="cartao">
        <h2>Sair</h2>
        <p class="detalhe">
          Saindo de todos os dispositivos, as sessões abertas no computador da escola e em outros
          celulares param de valer na hora.
        </p>
        <div class="acoes">
          <button type="button" class="secundario" (click)="sessao.sair()">
            Sair deste aparelho
          </button>
          <button type="button" class="perigo" (click)="sairDeTodos()" [disabled]="saindo()">
            Sair de todos os dispositivos
          </button>
        </div>
      </section>
    }
  `,
  styles: `
    section {
      margin-bottom: 1rem;
    }

    .detalhe {
      font-size: 0.85rem;
      color: var(--texto-suave);
      margin-bottom: 0.4rem;
    }

    .etiqueta {
      margin-right: 0.3rem;
    }

    .capacidades {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      font-size: 0.78rem;
    }

    .capacidades li {
      background: var(--fundo-suave);
      color: var(--texto-suave);
      border-radius: 999px;
      padding: 0.15rem 0.6rem;
      font-family: ui-monospace, 'SFMono-Regular', Menlo, monospace;
    }

    .acoes {
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-top: 0.75rem;
    }
  `,
})
export class Conta {
  protected readonly sessao = inject(Sessao);
  protected readonly saindo = signal(false);

  protected readonly nomeDoPerfil = computed(() => {
    const perfil = this.sessao.usuario()?.perfil;
    return perfil ? NOME_DO_PERFIL[perfil] : '';
  });

  protected readonly turmas = computed(() =>
    (this.sessao.usuario()?.atribuicoes ?? [])
      .map((item) => item.turma.nome_exibicao + (item.disciplina ? ` (${item.disciplina})` : ''))
      .join(', '),
  );

  protected quando(iso: string | null): string {
    return desdeQuando(iso);
  }

  protected hora(iso: string): string {
    return horaCurta(iso);
  }

  async sairDeTodos(): Promise<void> {
    this.saindo.set(true);
    await this.sessao.sair(true);
  }
}
