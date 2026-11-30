import { AfterViewInit, Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';

import { Api } from '../nucleo/api';
import { Google } from '../nucleo/google';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

@Component({
  selector: 'co-entrada',
  imports: [FormsModule, Icone],
  template: `
    <header class="pbar">
      <span class="brand">
        <svg aria-hidden="true"><use href="#logo" /></svg>
        <span class="brand-name">Coordena</span>
      </span>
      <span class="pbar-note">{{ nomeDaEscola() }}</span>
    </header>

    <section class="login" aria-labelledby="titulo-da-entrada">
      <div class="login-in">
        <div>
          <span class="scope"><co-i nome="book" tam="sm" />{{ nomeDaEscola() }}</span>
          <h1 id="titulo-da-entrada">A conversa da escola, <em>num lugar só</em>.</h1>
          <p class="lede">
            Mensagens da equipe, comunicados com confirmação de leitura, a frequência dos alunos com
            faltas justificadas e alertas, o calendário letivo e os arquivos do Drive da escola.
          </p>
          <p class="fine">
            O acesso é só da equipe da escola. Alunos e famílias não entram aqui. Se você ainda não
            tem senha, peça à direção.
          </p>
        </div>

        <div class="caixa-de-entrada">
          <form class="form-de-entrada" (ngSubmit)="entrar()">
            <h2>Entrar</h2>

            <div class="field">
              <label for="email">E-mail da escola</label>
              <input
                id="email"
                type="email"
                name="email"
                autocomplete="username"
                inputmode="email"
                autocapitalize="off"
                spellcheck="false"
                required
                [(ngModel)]="email"
                [disabled]="sessao.carregando()"
              />
            </div>

            <div class="field">
              <label for="senha">Senha</label>
              <span class="caixa-da-senha">
                <input
                  id="senha"
                  [type]="mostrarSenha() ? 'text' : 'password'"
                  name="senha"
                  autocomplete="current-password"
                  required
                  [(ngModel)]="senha"
                  [disabled]="sessao.carregando()"
                />
                <button
                  class="icon-btn"
                  type="button"
                  [attr.aria-label]="mostrarSenha() ? 'Esconder a senha' : 'Mostrar a senha'"
                  [attr.aria-pressed]="mostrarSenha()"
                  (click)="mostrarSenha.set(!mostrarSenha())"
                >
                  <co-i nome="eye" tam="sm" />
                </button>
              </span>
            </div>

            @if (sessao.erro()) {
              <p class="warnbox" role="alert">
                <co-i nome="alert" tam="sm" /><span>{{ sessao.erro() }}</span>
              </p>
            }

            <button
              class="btn primary"
              type="submit"
              style="width: 100%; height: 44px"
              [disabled]="!podeEntrar() || sessao.carregando()"
            >
              {{ sessao.carregando() ? 'Entrando…' : 'Entrar' }}
            </button>

            <p class="esqueci">
              Esqueceu a senha? A direção da escola define uma nova para você em
              <strong>Equipe</strong>.
            </p>
          </form>

          <div class="ou"><span>ou</span></div>

          <div #botaoDoGoogle class="botao-do-google"></div>
          @if (!googlePronto()) {
            <!--
              Enquanto não há client ID, este botão fica no lugar do que o script
              do Google desenha. Ele segue a especificação pública do Google para
              o botão de entrada: 40px de altura, canto de 4px, borda #747775,
              Roboto Medium 14px e a marca à esquerda, com 12px de folga.
            -->
            <button class="botao-google-padrao" type="button" (click)="avisarSobreOGoogle()">
              @if (marca(); as arquivo) {
                <img class="marca" [src]="arquivo" alt="" width="18" height="18" />
              } @else {
                <span class="marca sem-arquivo" aria-hidden="true"></span>
              }
              <span class="rotulo">Fazer login com o Google</span>
            </button>
            @if (recado()) {
              <p class="fine">{{ recado() }}</p>
            }
          }
        </div>
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
    }

    .caixa-de-entrada {
      display: grid;
      gap: 16px;
      align-content: start;
      max-width: 420px;
      width: 100%;
      padding: 22px 24px 24px;
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 14px;
      box-shadow: var(--shadow);
    }

    .form-de-entrada {
      display: grid;
      gap: 14px;
    }

    .form-de-entrada h2 {
      margin: 0;
      font-family: var(--f-display);
      font-weight: 700;
      font-size: 22px;
    }

    .form-de-entrada input {
      height: 44px;
    }

    .caixa-da-senha {
      position: relative;
      display: block;
    }

    .caixa-da-senha input {
      width: 100%;
      padding-right: 46px;
    }

    .caixa-da-senha .icon-btn {
      position: absolute;
      right: 3px;
      top: 3px;
      width: 38px;
      height: 38px;
    }

    .esqueci {
      margin: 0;
      font-size: 13px;
      color: var(--ink-3);
    }

    .ou {
      display: flex;
      align-items: center;
      gap: 12px;
      color: var(--ink-3);
      font-size: 13px;
    }

    .ou::before,
    .ou::after {
      content: '';
      flex: 1;
      height: 1px;
      background: var(--line);
    }

    .botao-do-google:not(:empty) {
      min-height: 40px;
    }

    /* Especificação pública do Google para o botão de entrada, tema claro. */
    .botao-google-padrao {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      width: 100%;
      height: 40px;
      padding: 0 12px;
      border: 1px solid #747775;
      border-radius: 4px;
      background: #ffffff;
      color: #1f1f1f;
      font-family: Roboto, var(--f-ui);
      font-weight: 500;
      font-size: 14px;
      letter-spacing: 0.25px;
      transition: background-color 0.15s;
    }

    .botao-google-padrao:hover {
      background: #f7f8f8;
    }

    .botao-google-padrao:active {
      background: #eff0f0;
    }

    .botao-google-padrao .marca {
      width: 18px;
      height: 18px;
      flex: none;
    }

    /* Sem o arquivo da marca, um lugar neutro no mesmo tamanho: a marca do
       Google não é desenhada por nós. */
    .botao-google-padrao .marca.sem-arquivo {
      border: 1px solid #dadce0;
      border-radius: 50%;
      background: #f1f3f4;
    }

    @media (prefers-color-scheme: dark) {
      :host-context(:root:not([data-theme='light'])) .botao-google-padrao {
        background: #131314;
        border-color: #8e918f;
        color: #e3e3e3;
      }

      :host-context(:root:not([data-theme='light'])) .botao-google-padrao:hover {
        background: #1e1f20;
      }
    }

    .warnbox {
      margin: 0;
    }
  `,
})
export class Entrada implements AfterViewInit {
  protected readonly sessao = inject(Sessao);
  private readonly google = inject(Google);
  private readonly api = inject(Api);

  private readonly botaoDoGoogle = viewChild.required<ElementRef<HTMLElement>>('botaoDoGoogle');

  protected readonly email = signal('');
  protected readonly senha = signal('');
  protected readonly mostrarSenha = signal(false);
  protected readonly googlePronto = signal(false);

  /**
   * Onde procurar a marca do Google, em ordem. O arquivo vem do kit oficial do
   * Google (ver public/LEIA-ME-google-g.txt) e pode ser SVG ou PNG. Sem nenhum
   * deles, o botão mostra um espaço neutro: a marca registrada não é desenhada
   * aqui.
   *
   * A procura acontece antes de desenhar, e não por evento de erro na <img>,
   * para não depender da ordem em que o navegador dispara os erros.
   */
  private readonly CAMINHOS_DA_MARCA = ['google-g.svg', 'google-g.png'];
  protected readonly marca = signal<string | null>(null);

  private async procurarMarca(): Promise<void> {
    for (const caminho of this.CAMINHOS_DA_MARCA) {
      const existe = await new Promise<boolean>((resolver) => {
        const imagem = new Image();
        imagem.onload = () => resolver(true);
        imagem.onerror = () => resolver(false);
        imagem.src = caminho;
      });
      if (existe) {
        this.marca.set(caminho);
        return;
      }
    }
  }
  protected readonly recado = signal<string | null>(null);
  protected readonly nomeDaEscola = signal('Escola Estadual');

  constructor() {
    void this.carregarNomeDaEscola();
    void this.procurarMarca();
  }

  private async carregarNomeDaEscola(): Promise<void> {
    try {
      const saude = await firstValueFrom(this.api.get<{ escola?: string }>('/saude'));
      if (saude.escola) {
        this.nomeDaEscola.set(saude.escola);
      }
    } catch {
      this.recado.set(
        'Não consegui falar com o servidor do Coordena agora. Confira se ele está no ar e recarregue a página.',
      );
    }
  }

  protected podeEntrar(): boolean {
    return this.email().trim().length > 4 && this.senha().length > 0;
  }

  protected async entrar(): Promise<void> {
    if (!this.podeEntrar() || this.sessao.carregando()) {
      return;
    }
    await this.sessao.entrarComSenha(this.email().trim(), this.senha());
    if (!this.sessao.erro()) {
      this.senha.set('');
    }
  }

  protected avisarSobreOGoogle(): void {
    this.recado.set(
      'A entrada pela conta Google do Workspace da escola depende da liberação do app pela SEE-MG. Enquanto isso, use o seu e-mail e senha.',
    );
  }

  async ngAfterViewInit(): Promise<void> {
    try {
      await this.google.desenharBotao(this.botaoDoGoogle().nativeElement, (credencial) =>
        this.sessao.entrarComGoogle(credencial),
      );
      this.googlePronto.set(true);
    } catch {
      // Sem o Google configurado, a entrada por e-mail e senha continua valendo.
      this.googlePronto.set(false);
    }
  }
}
