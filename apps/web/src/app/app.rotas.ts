import { Routes } from '@angular/router';

import {
  guardaDeAprovado,
  guardaDeCapacidade,
  guardaDeSessao,
  guardaDeVisitante,
} from './nucleo/guardas';

export const rotas: Routes = [
  {
    path: 'entrar',
    title: 'Entrar no Coordena',
    canActivate: [guardaDeVisitante],
    loadComponent: () => import('./paginas/entrada').then((m) => m.Entrada),
  },
  {
    path: 'pendente',
    title: 'Aguardando liberação',
    canActivate: [guardaDeSessao],
    loadComponent: () => import('./paginas/pendente').then((m) => m.Pendente),
  },
  {
    path: '',
    canActivate: [guardaDeAprovado],
    loadComponent: () => import('./layout/casca').then((m) => m.Casca),
    children: [
      {
        path: '',
        title: 'Coordena',
        loadComponent: () => import('./paginas/inicio').then((m) => m.Inicio),
      },
      {
        path: 'turmas',
        title: 'Turmas',
        loadComponent: () => import('./paginas/turmas').then((m) => m.Turmas),
      },
      {
        path: 'equipe',
        title: 'Equipe',
        canActivate: [guardaDeCapacidade('usuarios.aprovar')],
        loadComponent: () => import('./paginas/equipe').then((m) => m.Equipe),
      },
      {
        path: 'conta',
        title: 'Minha conta',
        loadComponent: () => import('./paginas/conta').then((m) => m.Conta),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
