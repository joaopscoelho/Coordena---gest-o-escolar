import { Component, inject } from '@angular/core';

import { Sessao } from '../nucleo/sessao';

@Component({
  selector: 'co-pendente',
  template: `
    <main>
      <div class="cartao">
        <span class="relogio" aria-hidden="true">◷</span>
        <h1>Falta só a liberação</h1>
        <p>
          Olá, {{ sessao.primeiroNome() }}. A sua conta já está no sistema, e a direção precisa
          definir o seu perfil e as suas turmas antes de liberar o acesso.
        </p>
        <p class="ajuda">
          Entrando com <strong>{{ sessao.usuario()?.email }}</strong>
        </p>
        <div class="acoes">
          <button type="button" (click)="verificar()" [disabled]="sessao.carregando()">
            Já liberaram, verificar
          </button>
          <button type="button" class="secundario" (click)="sessao.sair()">Sair</button>
        </div>
      </div>
    </main>
  `,
  styles: `
    main {
      display: grid;
      place-items: center;
      min-height: 100dvh;
      padding: 1.5rem;
    }

    .cartao {
      max-width: 420px;
      text-align: center;
    }

    .relogio {
      display: block;
      font-size: 2.5rem;
      color: var(--primaria);
      margin-bottom: 0.5rem;
    }

    .acoes {
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      justify-content: center;
      margin-top: 1.25rem;
    }
  `,
})
export class Pendente {
  protected readonly sessao = inject(Sessao);

  async verificar(): Promise<void> {
    const usuario = await this.sessao.carregar();
    if (usuario && usuario.perfil !== 'pendente') {
      location.href = '/';
    }
  }
}
