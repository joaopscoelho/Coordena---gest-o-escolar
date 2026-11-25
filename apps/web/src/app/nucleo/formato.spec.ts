import { describe, expect, it } from 'vitest';

import { dataCurta, desdeQuando, iniciais, porcentagem } from './formato';

describe('porcentagem', () => {
  it('usa vírgula, como se escreve em português', () => {
    expect(porcentagem(0.751)).toBe('75,1%');
  });

  it('mostra um traço quando não há número', () => {
    expect(porcentagem(null)).toBe('—');
    expect(porcentagem(undefined)).toBe('—');
  });

  it('aceita mudar as casas decimais', () => {
    expect(porcentagem(0.75, 0)).toBe('75%');
  });
});

describe('dataCurta', () => {
  it('escreve no formato brasileiro e no fuso da escola', () => {
    // 2026-02-04T02:00:00Z ainda é 3 de fevereiro em Brasília.
    expect(dataCurta('2026-02-04T02:00:00Z')).toBe('03/02/2026');
  });
});

describe('desdeQuando', () => {
  const agora = new Date('2026-11-25T12:00:00Z');

  it('resume minutos, horas e dias', () => {
    expect(desdeQuando('2026-11-25T11:59:40Z', agora)).toBe('agora');
    expect(desdeQuando('2026-11-25T11:30:00Z', agora)).toBe('há 30 min');
    expect(desdeQuando('2026-11-25T09:00:00Z', agora)).toBe('há 3 h');
    expect(desdeQuando('2026-11-24T09:00:00Z', agora)).toBe('ontem');
    expect(desdeQuando('2026-11-22T09:00:00Z', agora)).toBe('há 3 dias');
  });

  it('volta para a data quando passa de uma semana', () => {
    expect(desdeQuando('2026-10-01T09:00:00Z', agora)).toBe('01/10/2026');
  });
});

describe('iniciais', () => {
  it('usa o primeiro e o último nome', () => {
    expect(iniciais('Marina Fictícia da Silva')).toBe('MS');
    expect(iniciais('Rui')).toBe('RU');
    expect(iniciais('   ')).toBe('?');
  });
});
