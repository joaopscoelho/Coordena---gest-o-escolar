import { HttpInterceptorFn } from '@angular/common/http';

import { ambiente } from '../../ambiente/ambiente';

const COOKIE_CSRF = 'coordena_csrf';
const CABECALHO_CSRF = 'X-Coordena-CSRF';
const METODOS_SEGUROS = new Set(['GET', 'HEAD', 'OPTIONS']);

export function lerCookie(nome: string): string | null {
  const encontrado = document.cookie.split('; ').find((parte) => parte.startsWith(`${nome}=`));
  return encontrado ? decodeURIComponent(encontrado.slice(nome.length + 1)) : null;
}

/**
 * Manda o cookie de sessão em todo pedido e copia o cookie de CSRF para o
 * cabeçalho nos pedidos que alteram dados (double submit cookie).
 */
export const interceptadorDaApi: HttpInterceptorFn = (pedido, seguir) => {
  const paraApi = pedido.url.startsWith(ambiente.urlDaApi) || pedido.url.startsWith('/api');
  if (!paraApi) {
    return seguir(pedido);
  }

  let ajustado = pedido.clone({ withCredentials: true });

  if (!METODOS_SEGUROS.has(pedido.method.toUpperCase())) {
    const csrf = lerCookie(COOKIE_CSRF);
    if (csrf) {
      ajustado = ajustado.clone({ setHeaders: { [CABECALHO_CSRF]: csrf } });
    }
  }

  return seguir(ajustado);
};
