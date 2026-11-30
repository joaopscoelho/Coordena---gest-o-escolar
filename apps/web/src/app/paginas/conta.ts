import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { corDoAvatar, horaCurta, iniciais, quando } from '../nucleo/formato';
import { Icone } from '../ui/icone';
import { NOME_DO_PERFIL, PreferenciaDeNotificacao } from '../nucleo/modelos';
import { Push } from '../nucleo/push';
import { Sessao } from '../nucleo/sessao';

@Component({
  selector: 'co-conta',
  imports: [FormsModule, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in" style="max-width: 860px">
          @let usuario = sessao.usuario();
          <div class="page-head">
            <div>
              <h1 class="view-title">Minha conta</h1>
              <p class="sub">
                <span class="scope"><co-i nome="user" tam="sm" />{{ nomeDoPerfil() }}</span>
                <span>{{ usuario?.escola?.nome }}</span>
              </p>
            </div>
          </div>

          @if (usuario) {
            <section class="panel">
              <div class="panel-b">
                <div style="display: flex; gap: 14px; align-items: center">
                  <span class="avatar" [attr.data-c]="cor(usuario.nome)" aria-hidden="true">{{
                    sigla(usuario.nome)
                  }}</span>
                  <div>
                    <b style="font-size: 17px">{{ usuario.nome }}</b>
                    <div class="muted">{{ usuario.email }}</div>
                  </div>
                </div>
                <ul class="vlist" style="margin-top: 14px">
                  @if (usuario.atribuicoes.length) {
                    <li>
                      <co-i nome="book" tam="sm" /><span>Turmas: {{ turmas() }}</span>
                    </li>
                  }
                  <li>
                    <co-i nome="eye" tam="sm" /><span
                      >Último acesso: {{ quando(usuario.ultimo_acesso_em) }}</span
                    >
                  </li>
                  @if (usuario.sessao_expira_em) {
                    <li>
                      <co-i nome="lock" tam="sm" /><span
                        >Esta sessão vale até {{ hora(usuario.sessao_expira_em) }}</span
                      >
                    </li>
                  }
                </ul>
              </div>
            </section>

            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Notificações</h2>
                  <p>Valem para este aparelho e para os avisos do app.</p>
                </div>
              </div>
              <div class="panel-b" style="padding: 4px 0 6px">
                @if (push.erro()) {
                  <div class="warnbox" style="margin: 10px 16px" role="alert">
                    <co-i nome="alert" tam="sm" />{{ push.erro() }}
                  </div>
                }
                <div class="pref">
                  <span>
                    <b>Receber notificação neste aparelho</b>
                    <small
                      >No iPhone, as notificações só chegam com o app adicionado à tela de
                      início.</small
                    >
                  </span>
                  <label class="toggle">
                    <span class="sr">Notificação neste aparelho</span>
                    <input
                      type="checkbox"
                      name="push"
                      [checked]="push.inscrito()"
                      (change)="alternarPush()"
                    />
                  </label>
                </div>

                @let escolha = preferencia();
                @if (escolha) {
                  <div class="pref">
                    <span>
                      <b
                        >Silêncio das {{ escolha.hora_inicio_silencio }}h às
                        {{ escolha.hora_fim_silencio }}h</b
                      >
                      <small>Comunicado marcado como urgente pela direção chega mesmo assim.</small>
                    </span>
                    <label class="toggle">
                      <span class="sr">Silêncio noturno</span>
                      <input
                        type="checkbox"
                        name="silencio-noturno"
                        [ngModel]="escolha.silencio_noturno"
                        (ngModelChange)="salvar({ silencio_noturno: $event })"
                      />
                    </label>
                  </div>
                  <div class="pref">
                    <span><b>Silêncio nos fins de semana</b></span>
                    <label class="toggle">
                      <span class="sr">Silêncio no fim de semana</span>
                      <input
                        type="checkbox"
                        name="silencio-fim-de-semana"
                        [ngModel]="escolha.silencio_fim_de_semana"
                        (ngModelChange)="salvar({ silencio_fim_de_semana: $event })"
                      />
                    </label>
                  </div>
                  <div class="pref">
                    <span>
                      <b>Resumo do dia</b>
                      <small>Um aviso só, em vez de um a cada mensagem.</small>
                    </span>
                    <label class="toggle">
                      <span class="sr">Resumo diário</span>
                      <input
                        type="checkbox"
                        name="resumo"
                        [ngModel]="escolha.resumo_diario"
                        (ngModelChange)="salvar({ resumo_diario: $event })"
                      />
                    </label>
                  </div>
                }
              </div>
            </section>

            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>Sair</h2>
                  <p>
                    Saindo de todos os dispositivos, as sessões abertas no computador da escola e em
                    outros celulares param de valer na hora.
                  </p>
                </div>
              </div>
              <div class="panel-b">
                <div class="toolbar">
                  <button class="btn" type="button" (click)="sessao.sair()">
                    <co-i nome="logout" tam="sm" />Sair deste aparelho
                  </button>
                  <button class="btn" type="button" (click)="sairDeTodos()" [disabled]="saindo()">
                    Sair de todos os dispositivos
                  </button>
                </div>
              </div>
            </section>
          }
        </div>
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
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
    return iso ? quando(iso) : 'nunca';
  }

  protected sigla(nome: string): string {
    return iniciais(nome);
  }

  protected cor(nome: string): number {
    return corDoAvatar(nome);
  }

  protected hora(iso: string): string {
    return horaCurta(iso);
  }

  async sairDeTodos(): Promise<void> {
    this.saindo.set(true);
    await this.sessao.sair(true);
  }
}
