import { Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { SwUpdate } from '@angular/service-worker';

import { ambiente } from '../ambiente/ambiente';

@Component({
  selector: 'co-app',
  imports: [RouterOutlet],
  template: `<router-outlet />`,
  styles: `
    /* A moldura do app vem do body: o componente raiz não entra no layout. */
    :host {
      display: contents;
    }
  `,
})
export class App {
  private readonly atualizacoes = inject(SwUpdate, { optional: true });

  constructor() {
    if (ambiente.producao && this.atualizacoes?.isEnabled) {
      this.atualizacoes.versionUpdates.subscribe((evento) => {
        if (evento.type === 'VERSION_READY') {
          document.location.reload();
        }
      });
    }
  }
}
