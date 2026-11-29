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
      { path: '', pathMatch: 'full', redirectTo: 'conversas' },
      {
        path: 'conversas',
        title: 'Conversas',
        loadComponent: () => import('./paginas/conversas').then((m) => m.Conversas),
        children: [
          {
            path: '',
            loadComponent: () => import('./paginas/conversa-vazia').then((m) => m.ConversaVazia),
          },
          {
            path: ':id',
            title: 'Conversa',
            loadComponent: () => import('./paginas/conversa').then((m) => m.Conversa),
          },
        ],
      },
      {
        path: 'arquivos',
        title: 'Arquivos da escola',
        loadComponent: () => import('./paginas/arquivos').then((m) => m.Arquivos),
      },
      {
        path: 'avisos',
        title: 'Avisos',
        loadComponent: () => import('./paginas/avisos').then((m) => m.Avisos),
      },
      {
        path: 'frequencia',
        title: 'Frequência',
        loadComponent: () => import('./paginas/frequencia').then((m) => m.Frequencia),
      },
      {
        path: 'frequencia/importar',
        title: 'Importar planilha',
        canActivate: [guardaDeCapacidade('planilhas.importar')],
        loadComponent: () => import('./paginas/importar').then((m) => m.Importar),
      },
      {
        path: 'conselho-tutelar',
        title: 'Conselho Tutelar',
        canActivate: [guardaDeCapacidade('conselho_tutelar.copiar')],
        loadComponent: () => import('./paginas/conselho-tutelar').then((m) => m.ConselhoTutelar),
      },
      {
        path: 'alunos/:id',
        title: 'Ficha do aluno',
        loadComponent: () => import('./paginas/aluno').then((m) => m.AlunoPagina),
      },
      {
        path: 'calendario',
        title: 'Calendário letivo',
        loadComponent: () => import('./paginas/calendario').then((m) => m.CalendarioPagina),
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
