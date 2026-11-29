import { Component, computed, input } from '@angular/core';

/**
 * Ícone do conjunto que fica no index.html.
 * Uso: <co-i nome="chat" /> ou <co-i nome="alert" tam="sm" extra="s-ico critical" />
 */
@Component({
  selector: 'co-i',
  template: `
    <svg [attr.class]="classe()" aria-hidden="true">
      <use [attr.href]="'#i-' + nome()" />
    </svg>
  `,
  styles: `
    :host {
      display: contents;
    }
  `,
})
export class Icone {
  readonly nome = input.required<string>();
  readonly tam = input<'' | 'sm' | 'lg'>('');
  readonly extra = input('');

  protected readonly classe = computed(() =>
    ['i', this.tam(), this.extra()].filter(Boolean).join(' '),
  );
}
