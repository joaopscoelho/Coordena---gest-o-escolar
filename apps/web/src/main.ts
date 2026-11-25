import { bootstrapApplication } from '@angular/platform-browser';

import { App } from './app/app';
import { configuracaoDoApp } from './app/app.config';

bootstrapApplication(App, configuracaoDoApp).catch((erro) => console.error(erro));
