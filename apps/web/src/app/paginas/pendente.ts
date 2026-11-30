import { Component, inject } from '@angular/core';

import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

@Component({
  selector: 'co-pendente',
  imports: [Icone],
  template: `
    <header class="pbar">
      <span class="brand">
        <svg aria-hidden="true"><use href="#logo" /></svg>
        <span class="brand-name">Coordena</span>
      </span>
    </header>

    <section class="login">
      <div class="login-in" style="grid-template-columns: minmax(0, 1fr)">
        <div style="max-width: 56ch">
          <span class="scope"><co-i nome="lock" tam="sm" />Acesso aguardando liberação</span>
          <h1>Falta só a <em>liberação</em>.</h1>
          <p class="lede">
            Olá, {{ sessao.primeiroNome() }}. A sua conta já está no sistema. A direção define o seu
            perfil e as suas turmas antes de liberar o acesso.
          </p>
          <p class="fine">Entrando com {{ sessao.usuario()?.email }}</p>
          <div class="toolbar" style="margin-top: 16px">
            <button
              class="btn primary"
              type="button"
              (click)="verificar()"
              [disabled]="sessao.carregando()"
            >
              <co-i nome="reset" tam="sm" />Já liberaram, verificar
            </button>
            <button class="btn" type="button" (click)="sessao.sair()">Sair</button>
          </div>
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
export class Pendente {
  protected readonly sessao = inject(Sessao);

  async verificar(): Promise<void> {
    const usuario = await this.sessao.carregar();
    if (usuario && usuario.perfil !== 'pendente') {
      location.href = '/';
    }
  }
}
