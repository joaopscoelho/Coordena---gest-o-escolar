import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { desdeQuando, horaCurta } from '../nucleo/formato';
import { NOME_DO_PERFIL, PreferenciaDeNotificacao } from '../nucleo/modelos';
import { Push } from '../nucleo/push';
import { Sessao } from '../nucleo/sessao';

@Component({
  selector: 'co-conta',
  imports: [FormsModule],
  template: `
    <h1>Minha conta</h1>

    @let usuario = sessao.usuario();
    @if (usuario) {
      <section class="cartao">
        <h2>{{ usuario.nome }}</h2>
        <p class="detalhe">{{ usuario.email }}</p>
        <p>
          <span class="etiqueta sucesso">{{ nomeDoPerfil() }}</span>
          <span class="etiqueta">{{ usuario.escola.nome }}</span>
        </p>
        @if (usuario.atribuicoes.length) {
          <p class="detalhe">Turmas: {{ turmas() }}</p>
        }
        <p class="detalhe">Último acesso: {{ quando(usuario.ultimo_acesso_em) }}</p>
        @if (usuario.sessao_expira_em) {
          <p class="detalhe">Esta sessão vale até {{ hora(usuario.sessao_expira_em) }}</p>
        }
      </section>

      <section class="cartao">
        <h2>O que você pode fazer</h2>
        <ul class="capacidades">
          @for (capacidade of usuario.capacidades; track capacidade) {
            <li>{{ capacidade }}</li>
          }
          @if (usuario.capacidades.length === 0) {
            <li class="ajuda">Nada liberado ainda.</li>
          }
        </ul>
      </section>

      <section class="cartao">
        <h2>Notificações</h2>
        @if (push.erro()) {
          <p class="aviso atencao" role="alert">{{ push.erro() }}</p>
        }

        <label class="opcao">
          <input
            type="checkbox"
            name="push"
            [checked]="push.inscrito()"
            (change)="alternarPush()"
          />
          <span>Receber notificação neste aparelho</span>
        </label>
        <p class="detalhe">
          No iPhone, as notificações só chegam com o app adicionado à tela de início.
        </p>

        @let escolha = preferencia();
        @if (escolha) {
          <label class="opcao">
            <input
              type="checkbox"
              name="silencio-noturno"
              [ngModel]="escolha.silencio_noturno"
              (ngModelChange)="salvar({ silencio_noturno: $event })"
            />
            <span>
              Silêncio das {{ escolha.hora_inicio_silencio }}h às {{ escolha.hora_fim_silencio }}h
            </span>
          </label>
          <label class="opcao">
            <input
              type="checkbox"
              name="silencio-fim-de-semana"
              [ngModel]="escolha.silencio_fim_de_semana"
              (ngModelChange)="salvar({ silencio_fim_de_semana: $event })"
            />
            <span>Silêncio nos fins de semana</span>
          </label>
          <label class="opcao">
            <input
              type="checkbox"
              name="resumo"
              [ngModel]="escolha.resumo_diario"
              (ngModelChange)="salvar({ resumo_diario: $event })"
            />
            <span>Resumo diário em vez de aviso a cada mensagem</span>
          </label>
          <p class="detalhe">
            Comunicado marcado como urgente pela direção chega mesmo no silêncio.
          </p>
        }
      </section>

      <section class="cartao">
        <h2>Sair</h2>
        <p class="detalhe">
          Saindo de todos os dispositivos, as sessões abertas no computador da escola e em outros
          celulares param de valer na hora.
        </p>
        <div class="acoes">
          <button type="button" class="secundario" (click)="sessao.sair()">
            Sair deste aparelho
          </button>
          <button type="button" class="perigo" (click)="sairDeTodos()" [disabled]="saindo()">
            Sair de todos os dispositivos
          </button>
        </div>
      </section>
    }
  `,
  styles: `
    section {
      margin-bottom: 1rem;
    }

    .detalhe {
      font-size: 0.85rem;
      color: var(--texto-suave);
      margin-bottom: 0.4rem;
    }

    .etiqueta {
      margin-right: 0.3rem;
    }

    .capacidades {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      font-size: 0.78rem;
    }

    .capacidades li {
      background: var(--fundo-suave);
      color: var(--texto-suave);
      border-radius: 999px;
      padding: 0.15rem 0.6rem;
      font-family: ui-monospace, 'SFMono-Regular', Menlo, monospace;
    }

    .acoes {
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-top: 0.75rem;
    }

    .opcao {
      display: flex;
      align-items: flex-start;
      gap: 0.55rem;
      margin-bottom: 0.6rem;
      font-weight: 500;
      color: var(--texto);
      font-size: 0.92rem;
    }

    .opcao input {
      width: auto;
      min-height: auto;
      margin-top: 0.15rem;
      accent-color: var(--primaria);
    }
  `,
})
export class Conta {
  protected readonly sessao = inject(Sessao);
  protected readonly push = inject(Push);
  protected readonly saindo = signal(false);
  protected readonly preferencia = signal<PreferenciaDeNotificacao | null>(null);

  constructor() {
    void this.push.verificarInscricao();
    void this.carregarPreferencia();
  }

  private async carregarPreferencia(): Promise<void> {
    try {
      this.preferencia.set(await this.push.preferencias());
    } catch {
      // Sem conexão: a seção de notificações fica fora da tela.
    }
  }

  protected async alternarPush(): Promise<void> {
    if (this.push.inscrito()) {
      await this.push.desativar();
    } else {
      await this.push.ativar();
    }
  }

  protected async salvar(mudancas: Partial<PreferenciaDeNotificacao>): Promise<void> {
    this.preferencia.set(await this.push.salvarPreferencias(mudancas));
  }

  protected readonly nomeDoPerfil = computed(() => {
    const perfil = this.sessao.usuario()?.perfil;
    return perfil ? NOME_DO_PERFIL[perfil] : '';
  });

  protected readonly turmas = computed(() =>
    (this.sessao.usuario()?.atribuicoes ?? [])
      .map((item) => item.turma.nome_exibicao + (item.disciplina ? ` (${item.disciplina})` : ''))
      .join(', '),
  );

  protected quando(iso: string | null): string {
    return desdeQuando(iso);
  }

  protected hora(iso: string): string {
    return horaCurta(iso);
  }

  async sairDeTodos(): Promise<void> {
    this.saindo.set(true);
    await this.sessao.sair(true);
  }
}
