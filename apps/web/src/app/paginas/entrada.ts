import { AfterViewInit, Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Api } from '../nucleo/api';
import { Google } from '../nucleo/google';
import { Sessao } from '../nucleo/sessao';

interface PessoaDaDemonstracao {
  email: string;
  nome: string;
  perfil: string;
}

@Component({
  selector: 'co-entrada',
  template: `
    <main>
      <div class="caixa">
        <span class="marca" aria-hidden="true">≡</span>
        <h1>Coordena</h1>
        <p class="linha">A comunicação da equipe e o acompanhamento da frequência, num só lugar.</p>

        @if (sessao.erro()) {
          <p class="aviso erro" role="alert">{{ sessao.erro() }}</p>
        }

        @if (erroDeConfiguracao()) {
          <p class="aviso atencao" role="alert">{{ erroDeConfiguracao() }}</p>
        }

        <div #botaoDoGoogle class="botao-do-google"></div>

        @if (sessao.carregando()) {
          <p class="ajuda">Entrando…</p>
        }

        @if (demonstracao()) {
          <section class="demonstracao">
            <p class="aviso atencao">
              Modo de demonstração ligado. Entre como uma das pessoas abaixo, sem senha.
            </p>
            <ul>
              @for (pessoa of pessoas(); track pessoa.email) {
                <li>
                  <button type="button" class="secundario" (click)="entrarComo(pessoa)">
                    <strong>{{ pessoa.nome }}</strong>
                    <small>{{ pessoa.perfil }}</small>
                  </button>
                </li>
              }
            </ul>
          </section>
        }

        <p class="rodape">
          Use a sua conta institucional da escola. O primeiro acesso fica aguardando a liberação da
          direção.
        </p>
      </div>
    </main>
  `,
  styles: `
    main {
      display: grid;
      place-items: center;
      min-height: 100dvh;
      padding: 1.5rem;
      background: linear-gradient(
        170deg,
        var(--verde-escuro),
        var(--verde) 55%,
        var(--fundo) 55.1%
      );
    }

    .caixa {
      width: 100%;
      max-width: 400px;
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio-grande);
      box-shadow: var(--sombra);
      padding: 2rem 1.5rem;
      text-align: center;
    }

    .marca {
      display: grid;
      place-items: center;
      width: 56px;
      height: 56px;
      margin: 0 auto 1rem;
      border-radius: 17px;
      background: var(--verde);
      color: #fff;
      font-size: 1.6rem;
    }

    h1 {
      margin-bottom: 0.25rem;
    }

    .linha {
      color: var(--texto-suave);
      margin-bottom: 1.5rem;
    }

    .botao-do-google {
      display: flex;
      justify-content: center;
      min-height: 44px;
    }

    .demonstracao {
      margin-top: 1.25rem;
      text-align: left;
    }

    .demonstracao ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.4rem;
    }

    .demonstracao button {
      width: 100%;
      flex-direction: column;
      align-items: flex-start;
      gap: 0;
      border-radius: var(--raio);
      padding: 0.5rem 0.8rem;
    }

    .demonstracao small {
      color: var(--texto-suave);
      font-weight: 400;
      font-size: 0.78rem;
    }

    .rodape {
      margin: 1.5rem 0 0;
      font-size: 0.8rem;
      color: var(--texto-suave);
    }

    .demonstracao {
      margin-top: 1.25rem;
      text-align: left;
    }

    .demonstracao ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.4rem;
    }

    .demonstracao button {
      width: 100%;
      flex-direction: column;
      align-items: flex-start;
      gap: 0;
      border-radius: var(--raio);
      padding: 0.5rem 0.8rem;
    }

    .demonstracao small {
      color: var(--texto-suave);
      font-weight: 400;
      font-size: 0.78rem;
    }
  `,
})
export class Entrada implements AfterViewInit {
  protected readonly sessao = inject(Sessao);
  private readonly google = inject(Google);
  private readonly api = inject(Api);

  private readonly botaoDoGoogle = viewChild.required<ElementRef<HTMLElement>>('botaoDoGoogle');
  protected readonly erroDeConfiguracao = signal<string | null>(null);
  protected readonly demonstracao = signal(false);
  protected readonly pessoas = signal<PessoaDaDemonstracao[]>([]);

  constructor() {
    void this.verificarDemonstracao();
  }

  /** O atalho de demonstração só aparece se o servidor disser que está ligado. */
  private async verificarDemonstracao(): Promise<void> {
    try {
      const saude = await firstValueFrom(this.api.get<{ modo_demonstracao: boolean }>('/saude'));
      if (!saude.modo_demonstracao) {
        return;
      }
      this.demonstracao.set(true);
      this.pessoas.set(
        await firstValueFrom(this.api.get<PessoaDaDemonstracao[]>('/auth/demonstracao/usuarios')),
      );
    } catch {
      // Sem resposta do servidor: a tela segue só com a entrada do Google.
    }
  }

  protected async entrarComo(pessoa: PessoaDaDemonstracao): Promise<void> {
    await this.sessao.entrarParaDemonstracao(pessoa.email);
  }

  async ngAfterViewInit(): Promise<void> {
    try {
      await this.google.desenharBotao(this.botaoDoGoogle().nativeElement, (credencial) =>
        this.sessao.entrarComGoogle(credencial),
      );
    } catch (erro) {
      this.erroDeConfiguracao.set(
        erro instanceof Error ? erro.message : 'Não consegui preparar a entrada do Google.',
      );
    }
  }
}
