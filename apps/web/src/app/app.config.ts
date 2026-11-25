import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import {
  ApplicationConfig,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
} from '@angular/core';
import { provideRouter, withComponentInputBinding, withViewTransitions } from '@angular/router';
import { provideServiceWorker } from '@angular/service-worker';

import { ambiente } from '../ambiente/ambiente';
import { rotas } from './app.rotas';
import { interceptadorDaApi } from './nucleo/interceptador';

export const configuracaoDoApp: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZonelessChangeDetection(),
    provideRouter(rotas, withComponentInputBinding(), withViewTransitions()),
    provideHttpClient(withFetch(), withInterceptors([interceptadorDaApi])),
    provideServiceWorker('ngsw-worker.js', {
      enabled: ambiente.producao,
      registrationStrategy: 'registerWhenStable:30000',
    }),
  ],
};
