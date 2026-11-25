import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { Sessao } from './sessao';

async function garantirUsuario(sessao: Sessao) {
  return sessao.usuario() ?? (await sessao.carregar());
}

/** Exige sessão aberta. */
export const guardaDeSessao: CanActivateFn = async () => {
  const sessao = inject(Sessao);
  const router = inject(Router);
  const usuario = await garantirUsuario(sessao);
  return usuario ? true : router.createUrlTree(['/entrar']);
};

/** Exige perfil já liberado pela direção (RF02). */
export const guardaDeAprovado: CanActivateFn = async () => {
  const sessao = inject(Sessao);
  const router = inject(Router);
  const usuario = await garantirUsuario(sessao);
  if (!usuario) {
    return router.createUrlTree(['/entrar']);
  }
  return usuario.perfil === 'pendente' ? router.createUrlTree(['/pendente']) : true;
};

/** Manda quem já entrou direto para dentro do app. */
export const guardaDeVisitante: CanActivateFn = async () => {
  const sessao = inject(Sessao);
  const router = inject(Router);
  const usuario = await garantirUsuario(sessao);
  if (!usuario) {
    return true;
  }
  return router.createUrlTree([usuario.perfil === 'pendente' ? '/pendente' : '/']);
};

/** Exige uma capacidade do perfil, como "turmas.gerir". */
export function guardaDeCapacidade(capacidade: string): CanActivateFn {
  return async () => {
    const sessao = inject(Sessao);
    const router = inject(Router);
    const usuario = await garantirUsuario(sessao);
    if (!usuario) {
      return router.createUrlTree(['/entrar']);
    }
    return usuario.capacidades.includes(capacidade) ? true : router.createUrlTree(['/']);
  };
}
