/** Formatações que aparecem em várias telas. Horário sempre no fuso da escola. */

const FUSO_DA_ESCOLA = 'America/Sao_Paulo';

export function porcentagem(fracao: number | null | undefined, casas = 1): string {
  if (fracao === null || fracao === undefined || Number.isNaN(fracao)) {
    return '—';
  }
  return `${(fracao * 100).toFixed(casas).replace('.', ',')}%`;
}

/** Uma data sem hora, como "2026-02-04", vinda da API. */
const SO_DATA = /^(\d{4})-(\d{2})-(\d{2})$/;

export function dataCurta(iso: string | null | undefined): string {
  if (!iso) {
    return '—';
  }
  // Data sem hora não pode passar pelo fuso: `new Date('2026-02-04')` é meia-noite
  // em UTC, que no horário de Brasília ainda é dia 3. O calendário letivo e os
  // períodos de falta justificada apareceriam um dia antes.
  const partes = SO_DATA.exec(iso);
  if (partes) {
    const [, ano, mes, dia] = partes;
    return `${dia}/${mes}/${ano}`;
  }
  return new Date(iso).toLocaleDateString('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone: FUSO_DA_ESCOLA,
  });
}

export function horaCurta(iso: string | null | undefined): string {
  if (!iso) {
    return '—';
  }
  return new Date(iso).toLocaleTimeString('pt-BR', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: FUSO_DA_ESCOLA,
  });
}

/** "agora", "há 5 min", "há 2 h", "ontem", ou a data. */
export function desdeQuando(iso: string | null | undefined, agora = new Date()): string {
  if (!iso) {
    return '—';
  }
  const minutos = Math.floor((agora.getTime() - new Date(iso).getTime()) / 60000);
  if (minutos < 1) {
    return 'agora';
  }
  if (minutos < 60) {
    return `há ${minutos} min`;
  }
  const horas = Math.floor(minutos / 60);
  if (horas < 24) {
    return `há ${horas} h`;
  }
  const dias = Math.floor(horas / 24);
  if (dias === 1) {
    return 'ontem';
  }
  if (dias < 7) {
    return `há ${dias} dias`;
  }
  return dataCurta(iso);
}

export function iniciais(nome: string): string {
  const partes = nome.trim().split(/\s+/).filter(Boolean);
  if (partes.length === 0) {
    return '?';
  }
  if (partes.length === 1) {
    return partes[0].slice(0, 2).toUpperCase();
  }
  return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
}

export function tamanhoDeArquivo(bytes: number | null | undefined): string {
  if (!bytes || bytes < 0) {
    return '—';
  }
  if (bytes >= 1024 * 1024) {
    return `${(bytes / 1024 / 1024).toFixed(1).replace('.', ',')} MB`;
  }
  return `${Math.max(Math.round(bytes / 1024), 1)} kB`;
}

/**
 * Tique de recibo da mensagem (RF07): enviada, alguém leu, todos leram.
 * Segue a convenção que a equipe já conhece dos aplicativos de mensagem.
 */
export function tiqueDeRecibo(
  lidas: number | null | undefined,
  destinatarios: number | null | undefined,
): string {
  if (!destinatarios) {
    return '';
  }
  const quantas = lidas ?? 0;
  if (quantas >= destinatarios) {
    return '✓✓';
  }
  return quantas > 0 ? '✓·' : '✓';
}
