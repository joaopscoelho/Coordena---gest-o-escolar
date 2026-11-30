import { Injectable } from '@angular/core';

import { ambiente } from '../../ambiente/ambiente';

const URL_DO_SCRIPT = 'https://accounts.google.com/gsi/client';

/** Carrega e controla o botão "Entrar com o Google" (RF01). */
@Injectable({ providedIn: 'root' })
export class Google {
  private carregando?: Promise<void>;
  private iniciado = false;

  get configurado(): boolean {
    return !!ambiente.googleClientId && !ambiente.googleClientId.startsWith('COLOQUE-AQUI');
  }

  private carregarScript(): Promise<void> {
    if (this.carregando) {
      return this.carregando;
    }
    this.carregando = new Promise<void>((resolver, rejeitar) => {
      if (typeof google !== 'undefined') {
        resolver();
        return;
      }
      const script = document.createElement('script');
      script.src = URL_DO_SCRIPT;
      script.async = true;
      script.defer = true;
      script.onload = () => resolver();
      script.onerror = () => rejeitar(new Error('Não consegui carregar a entrada do Google.'));
      document.head.appendChild(script);
    });
    return this.carregando;
  }

  /** Desenha o botão e chama `aoReceberToken` com o ID token do Google. */
  async desenharBotao(
    destino: HTMLElement,
    aoReceberToken: (credencial: string) => void,
  ): Promise<void> {
    if (!this.configurado) {
      throw new Error(
        'Falta configurar o googleClientId em src/ambiente/ambiente.ts para entrar com o Google.',
      );
    }
    await this.carregarScript();

    if (!this.iniciado) {
      google.accounts.id.initialize({
        client_id: ambiente.googleClientId,
        callback: (resposta) => aoReceberToken(resposta.credential),
        cancel_on_tap_outside: true,
        use_fedcm_for_prompt: true,
      });
      this.iniciado = true;
    }

    // Parâmetros do botão padrão do Google: quem desenha é o script deles, então
    // a marca, o texto e o contraste seguem as regras do Google sem nós copiarmos
    // nada. "signin_with" é o texto canônico de uma tela de entrada.
    google.accounts.id.renderButton(destino, {
      type: 'standard',
      theme: 'outline',
      size: 'large',
      text: 'signin_with',
      shape: 'rectangular',
      logo_alignment: 'left',
      locale: 'pt-BR',
      width: destino.clientWidth || 372,
    });
  }

  esquecerConta(): void {
    if (typeof google !== 'undefined' && this.iniciado) {
      google.accounts.id.disableAutoSelect();
    }
  }
}
