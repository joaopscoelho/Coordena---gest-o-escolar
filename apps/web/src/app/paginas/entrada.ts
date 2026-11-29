import { AfterViewInit, Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Api } from '../nucleo/api';
import { corDoAvatar, iniciais } from '../nucleo/formato';
import { Google } from '../nucleo/google';
import { Perfil } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

interface PessoaDaEscola {
  email: string;
  nome: string;
  perfil: string;
}

/** O que cada perfil alcança no app, pelas regras de acesso mínimo por perfil. */
const O_QUE_VE: Record<string, string> = {
  direcao: 'tudo da escola: todas as turmas, os motivos das faltas justificadas e os comunicados.',
  especialista:
    'todas as turmas, os motivos das faltas justificadas e as buscas ativas; não publica comunicados.',
  secretaria:
    'todas as turmas, importa as planilhas e registra as faltas justificadas com o documento.',
  professor: 'só as turmas em que dá aula, e vê que a falta foi justificada, sem o motivo.',
  pendente: 'nada ainda: o acesso fica aguardando a liberação da direção.',
};

const CARGO: Record<string, string> = {
  direcao: 'Diretora',
  especialista: 'Especialista em Educação Básica',
  secretaria: 'Secretaria',
  professor: 'Professor',
  pendente: 'Aguardando liberação',
};

@Component({
  selector: 'co-entrada',
  imports: [Icone],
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

          <div #botaoDoGoogle class="botao-do-google"></div>

          @if (!googlePronto()) {
            <button class="gbtn" type="button" (click)="avisarSobreOGoogle()">
              <span class="g"><co-i nome="user" tam="sm" /></span>
              Entrar com a conta da escola
            </button>
          }

          @if (sessao.erro()) {
            <p class="aviso-erro" role="alert">
              <co-i nome="alert" tam="sm" />{{ sessao.erro() }}
            </p>
          }

          @if (recado()) {
            <p class="aviso-erro" role="status"><co-i nome="info" tam="sm" />{{ recado() }}</p>
          }

          <p class="fine">
            Cada pessoa entra com a conta institucional da escola, e o app usa as permissões que ela
            já tem no Drive. O primeiro acesso de alguém novo fica aguardando a liberação da direção.
          </p>
        </div>

        @if (pessoas().length) {
          <div class="badges" role="group" aria-labelledby="titulo-dos-crachas">
            <p class="badges-h" id="titulo-dos-crachas">Entrar como</p>
            @for (pessoa of pessoas(); track pessoa.email) {
              <button
                class="cracha"
                type="button"
                [class.loading]="entrando() === pessoa.email"
                [disabled]="entrando() !== null"
                (click)="entrarComo(pessoa)"
              >
                <span class="who-row">
                  <span class="avatar" [attr.data-c]="cor(pessoa.nome)" aria-hidden="true">{{
                    sigla(pessoa.nome)
                  }}</span>
                  <span>
                    <b>{{ pessoa.nome }}</b>
                    <span class="cargo">{{
                      entrando() === pessoa.email ? 'Entrando…' : cargo(pessoa.perfil)
                    }}</span>
                  </span>
                </span>
                <span class="mail">{{ pessoa.email }}</span>
                <span class="sees"><strong>Vê:</strong> {{ oQueVe(pessoa.perfil) }}</span>
              </button>
            }
          </div>
        }
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
    }

    .botao-do-google {
      display: flex;
      min-height: 0;
    }

    .botao-do-google:not(:empty) {
      min-height: 44px;
      margin-bottom: 4px;
    }

    .aviso-erro {
      display: flex;
      gap: 8px;
      align-items: flex-start;
      margin: 12px 0 0;
      font-size: 14px;
      color: var(--critical-text);
    }
  `,
})
export class Entrada implements AfterViewInit {
  protected readonly sessao = inject(Sessao);
  private readonly google = inject(Google);
  private readonly api = inject(Api);

  private readonly botaoDoGoogle = viewChild.required<ElementRef<HTMLElement>>('botaoDoGoogle');
  protected readonly googlePronto = signal(false);
  protected readonly recado = signal<string | null>(null);
  protected readonly pessoas = signal<PessoaDaEscola[]>([]);
  protected readonly nomeDaEscola = signal('Escola Estadual');
  protected readonly entrando = signal<string | null>(null);

  constructor() {
    void this.carregarPessoas();
  }

  /** A lista de quem já tem acesso vem do servidor. */
  private async carregarPessoas(): Promise<void> {
    try {
      const saude = await firstValueFrom(
        this.api.get<{ modo_demonstracao: boolean; escola?: string }>('/saude'),
      );
      if (saude.escola) {
        this.nomeDaEscola.set(saude.escola);
      }
      if (!saude.modo_demonstracao) {
        return;
      }
      this.pessoas.set(
        await firstValueFrom(this.api.get<PessoaDaEscola[]>('/auth/demonstracao/usuarios')),
      );
    } catch {
      this.recado.set(
        'Não consegui falar com o servidor do Coordena agora. Confira se ele está no ar e recarregue a página.',
      );
    }
  }

  protected sigla(nome: string): string {
    return iniciais(nome);
  }

  protected cor(nome: string): number {
    return corDoAvatar(nome);
  }

  protected cargo(perfil: string): string {
    return CARGO[perfil] ?? perfil;
  }

  protected oQueVe(perfil: string): string {
    return O_QUE_VE[perfil as Perfil] ?? '';
  }

  protected avisarSobreOGoogle(): void {
    this.recado.set(
      'A entrada pela conta Google do Workspace da escola depende da liberação do app pela SEE-MG. Enquanto isso, entre pelo seu nome na lista ao lado.',
    );
  }

  protected async entrarComo(pessoa: PessoaDaEscola): Promise<void> {
    this.entrando.set(pessoa.email);
    try {
      await this.sessao.entrarParaDemonstracao(pessoa.email);
    } finally {
      this.entrando.set(null);
    }
  }

  async ngAfterViewInit(): Promise<void> {
    try {
      await this.google.desenharBotao(this.botaoDoGoogle().nativeElement, (credencial) =>
        this.sessao.entrarComGoogle(credencial),
      );
      this.googlePronto.set(true);
    } catch {
      // Sem o Google configurado, a tela segue com a lista de pessoas da escola.
      this.googlePronto.set(false);
    }
  }
}
