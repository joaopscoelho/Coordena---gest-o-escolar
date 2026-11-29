import { Component } from '@angular/core';

/** O que aparece ao lado da lista enquanto nenhuma conversa está aberta. */
@Component({
  selector: 'co-conversa-vazia',
  template: `
    <section class="main">
      <div class="chat-empty">
        <div class="box">
          <h2>Escolha uma conversa</h2>
          <p>
            Cada turma tem um grupo da equipe, e a direção publica no canal de comunicados.
          </p>
          <ul>
            <li>As mensagens ficam no servidor da escola, separadas do WhatsApp pessoal.</li>
            <li>Comunicados da direção pedem confirmação de leitura.</li>
            <li>Os alertas de frequência chegam no grupo da turma.</li>
          </ul>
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
export class ConversaVazia {}
