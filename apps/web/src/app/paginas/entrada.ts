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
              Botão do próprio Coordena, de propósito: o botão padrão do Google,
              com a marca registrada dele, quem desenha é o script do Google,
              assim que houver client ID.
            -->
            <button class="gbtn" type="button" (click)="avisarSobreOGoogle()">
              <span class="g"><co-i nome="user" tam="sm" /></span>
              Entrar com a conta Google da escola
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
      min-height: 44px;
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

  protected readonly recado = signal<string | null>(null);
  protected readonly nomeDaEscola = signal('Escola Estadual');

  constructor() {
    void this.carregarNomeDaEscola();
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
