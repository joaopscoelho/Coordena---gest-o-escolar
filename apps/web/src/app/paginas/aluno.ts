import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { ambiente } from '../../ambiente/ambiente';
import { dataCurta, porcentagem, quando } from '../nucleo/formato';
import { Icone } from '../ui/icone';
import {
  AnexoCriado,
  AvisoDaJustificativa,
  FichaDoAluno,
  JustificativaNaFicha,
  MOTIVOS_QUE_SAEM_DA_CONTA,
  MotivoLegal,
  NOME_DO_MOTIVO,
  NOME_DO_RESULTADO,
  ResultadoBuscaAtiva,
} from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

const MOTIVOS: MotivoLegal[] = [
  'atestado',
  'exercicios_domiciliares',
  'gestante',
  'guarda_religiosa',
  'servico_militar',
  'obito_na_familia',
  'outro',
];

const RESULTADOS: ResultadoBuscaAtiva[] = [
  'retornou',
  'transferido',
  'sem_contato',
  'conselho_tutelar',
  'outro',
];

@Component({
  selector: 'co-aluno',
  imports: [FormsModule, RouterLink, Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <a class="link" routerLink="/frequencia">‹ Voltar para a frequência</a>
              <h1 class="view-title">{{ ficha()?.aluno?.nome ?? 'Ficha do aluno' }}</h1>
              <p class="sub">
                <span class="scope"
                  ><co-i nome="book" tam="sm" />{{
                    ficha()?.turma?.nome_exibicao ?? 'Sem turma'
                  }}</span
                >
                <span>Matrícula {{ ficha()?.aluno?.matricula }}</span>
                @if (ficha()?.aluno?.participa_pe_de_meia) {
                  <span>Participa do Pé-de-Meia</span>
                }
              </p>
            </div>
            <div class="toolbar">
              @if (podeJustificar()) {
                <button class="btn" type="button" (click)="abrirJustificativa()">
                  <co-i nome="file" tam="sm" />Registrar falta justificada
                </button>
              }
              @if (podeAcompanhar() && !ficha()?.busca_ativa) {
                <button class="btn primary" type="button" (click)="abrirBusca()">
                  <co-i nome="busca" tam="sm" />Iniciar busca ativa
                </button>
              }
            </div>
          </div>

          @if (erro()) {
            <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
          }

          <div class="stats">
            <div class="stat">
              <div class="l">Frequência no ano</div>
              <div class="v num">{{ presenca() }}</div>
              <div class="n">
                {{ ficha()?.retrato?.faltas ?? 0 }} faltas em
                {{ ficha()?.retrato?.dias_letivos ?? 0 }} dias
              </div>
            </div>
            <div class="stat">
              <div class="l">Faltas seguidas</div>
              <div class="v num">{{ ficha()?.retrato?.faltas_seguidas ?? 0 }}</div>
              <div class="n">dias letivos sem vir</div>
            </div>
            <div class="stat">
              <div class="l">Faltas justificadas</div>
              <div class="v num">{{ totalJustificado() }}</div>
              <div class="n">{{ totalCompensado() }} saem da conta por lei</div>
            </div>
            <div class="stat">
              <div class="l">Média parcial</div>
              <div class="v num">{{ numero(ficha()?.retrato?.media) }}</div>
              <div class="n">conforme a última planilha</div>
            </div>
          </div>

          <section class="panel" aria-labelledby="titulo-alertas">
            <div class="panel-h">
              <div>
                <h2 id="titulo-alertas">Alertas</h2>
                <p>Cada alerta traz a regra que o gerou.</p>
              </div>
            </div>
            <div class="panel-b">
              @if ((ficha()?.alertas ?? []).length) {
                <ul class="rule-list">
                  @for (alerta of ficha()?.alertas ?? []; track alerta.tipo) {
                    <li>
                      <span class="st" [class]="'st ' + severidade(alerta.severidade)">
                        <co-i [nome]="iconeDaSeveridade(alerta.severidade)" />{{
                          nomeDoAlerta(alerta.tipo)
                        }}
                      </span>
                      <span>{{ alerta.detalhe ?? '' }}</span>
                      <p>{{ alerta.explicacao }}</p>
                    </li>
                  }
                </ul>
              } @else {
                <div class="okbox">
                  <co-i nome="check" tam="sm" /><span>Sem alertas no momento.</span>
                </div>
              }
            </div>
          </section>

          <section class="panel" aria-labelledby="titulo-justificadas">
            <div class="panel-h">
              <div>
                <h2 id="titulo-justificadas">Faltas justificadas</h2>
                <p>
                  @if (podeJustificar()) {
                    O motivo e o documento ficam com a secretaria e a direção. Os professores da
                    turma veem só que a falta foi justificada.
                  } @else {
                    O motivo e o documento ficam com a secretaria e a direção. Aqui aparece só que a
                    falta foi justificada.
                  }
                </p>
              </div>
            </div>
            <div class="panel-b">
              @if (justificadas().length) {
                <ul class="jlist">
                  @for (item of justificadas(); track item.id) {
                    <li>
                      <span class="jrow">
                        <span class="jd">
                          <b class="num"
                            >{{ data(item.inicio) }}
                            @if (item.fim !== item.inicio) {
                              a {{ data(item.fim) }}
                            }
                          </b>
                          <small
                            >{{ item.dias_letivos }}
                            {{ item.dias_letivos === 1 ? 'dia letivo' : 'dias letivos' }}</small
                          >
                        </span>
                        <span>
                          <b>{{ item.motivo_em_palavras ?? 'Falta justificada' }}</b>
                          <small
                            >{{ item.base_legal ?? '' }}
                            @if (item.criado_por) {
                              · por {{ item.criado_por }}
                            }
                          </small>
                        </span>
                        @if (item.sai_da_conta) {
                          <span class="st good"><co-i nome="check" />Sai da conta</span>
                        } @else {
                          <span class="st info"><co-i nome="note" />Conta na frequência</span>
                        }
                      </span>
                    </li>
                  }
                </ul>
              } @else {
                <p class="muted" style="margin: 0">Nenhuma falta justificada registrada.</p>
              }
            </div>
          </section>

          @if (ficha()?.busca_ativa; as busca) {
            <section class="panel" aria-labelledby="titulo-busca">
              <div class="panel-h">
                <div>
                  <h2 id="titulo-busca">Busca ativa</h2>
                  <p>Aberta {{ quandoFoi(busca.aberta_em) }}. {{ busca.motivo ?? '' }}</p>
                </div>
                <span class="st serious"><co-i nome="busca" />{{ busca.situacao }}</span>
              </div>
              <div class="panel-b">
                @if (podeAcompanhar()) {
                  <div class="field">
                    <label for="contato">Registrar um contato com a família</label>
                    <textarea
                      id="contato"
                      name="contato"
                      [(ngModel)]="textoDoContato"
                      placeholder="Ex.: liguei para a mãe, que disse que o aluno volta na segunda."
                    ></textarea>
                  </div>
                  <div class="toolbar">
                    <button
                      class="btn primary"
                      type="button"
                      [disabled]="!textoDoContato().trim()"
                      (click)="registrarContato()"
                    >
                      <co-i nome="phone" tam="sm" />Salvar contato
                    </button>
                  </div>
                  <div class="row2" style="margin-top: 14px">
                    <div class="field">
                      <label for="resultado">Encerrar com o resultado</label>
                      <select id="resultado" name="resultado" [(ngModel)]="resultado">
                        @for (r of resultados; track r) {
                          <option [ngValue]="r">{{ nomeDoResultado(r) }}</option>
                        }
                      </select>
                    </div>
                    <div class="field">
                      <label for="obs-encerrar">Observação</label>
                      <input
                        id="obs-encerrar"
                        type="text"
                        name="obsEncerrar"
                        [(ngModel)]="observacao"
                      />
                    </div>
                  </div>
                  <div class="toolbar" style="margin-top: 8px">
                    <button class="btn" type="button" (click)="encerrar()">
                      Encerrar busca ativa
                    </button>
                  </div>
                }
              </div>
            </section>
          }

          <section class="panel" aria-labelledby="titulo-historico">
            <div class="panel-h">
              <div>
                <h2 id="titulo-historico">Histórico de acompanhamento</h2>
                <p>Tudo que a equipe registrou sobre este aluno.</p>
              </div>
            </div>
            <div class="panel-b">
              @if ((ficha()?.historico ?? []).length) {
                <ul class="timeline">
                  @for (registro of ficha()?.historico ?? []; track registro.id) {
                    <li>
                      <span>
                        <b>{{ registro.autor?.nome ?? 'Coordena' }}</b>
                        {{ registro.texto }}
                        <small>{{ quandoFoi(registro.criado_em) }}</small>
                      </span>
                    </li>
                  }
                </ul>
              } @else {
                <p class="muted" style="margin: 0">Nenhum registro ainda.</p>
              }

              <div class="field" style="margin-top: 14px">
                <label for="anotacao">Anotar algo na ficha</label>
                <textarea id="anotacao" name="anotacao" [(ngModel)]="textoDoRegistro"></textarea>
              </div>
              <label class="check">
                <input type="checkbox" name="publicar" [(ngModel)]="publicarNoGrupo" />
                <span>Enviar também para o grupo da turma</span>
              </label>
              <div class="toolbar" style="margin-top: 8px">
                <button
                  class="btn primary"
                  type="button"
                  [disabled]="!textoDoRegistro().trim()"
                  (click)="registrar()"
                >
                  <co-i nome="note" tam="sm" />Salvar na ficha
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>
    </section>

    @if (formularioDeJustificativa()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Registrar falta justificada</h2>
              <p>
                O motivo e o documento ficam com a secretaria e a direção. Os professores veem só
                que a falta foi justificada.
              </p>
            </div>
            <button
              class="icon-btn"
              type="button"
              aria-label="Fechar"
              (click)="formularioDeJustificativa.set(false)"
            >
              <co-i nome="x" />
            </button>
          </div>
          <form class="dlg-b">
            <div class="row2">
              <div class="field">
                <label for="just-inicio">Primeiro dia</label>
                <input
                  id="just-inicio"
                  type="date"
                  name="justInicio"
                  [(ngModel)]="justInicio"
                  (ngModelChange)="conferirPeriodo()"
                />
              </div>
              <div class="field">
                <label for="just-fim">Último dia</label>
                <input
                  id="just-fim"
                  type="date"
                  name="justFim"
                  [(ngModel)]="justFim"
                  (ngModelChange)="conferirPeriodo()"
                />
              </div>
            </div>

            @if (diasDoPeriodo() !== null) {
              <div class="okbox">
                <co-i nome="cal" tam="sm" />
                <span
                  ><b>{{ diasDoPeriodo() }} dias letivos</b> no período, pelo calendário da
                  escola.</span
                >
              </div>
            }
            @for (aviso of avisosDaJustificativa(); track aviso.texto) {
              <div [class]="aviso.grave ? 'warnbox' : 'info-strip'">
                <co-i [nome]="aviso.grave ? 'alert' : 'info'" tam="sm" /><span>{{
                  aviso.texto
                }}</span>
              </div>
            }

            <div class="field">
              <label for="just-motivo">Motivo</label>
              <select id="just-motivo" name="justMotivo" [(ngModel)]="justMotivo">
                @for (m of motivos; track m) {
                  <option [ngValue]="m">{{ nomeDoMotivo(m) }}</option>
                }
              </select>
              <p class="muted small">
                {{
                  saiDaConta(justMotivo())
                    ? 'Essas faltas saem da conta da frequência, como a lei prevê.'
                    : 'A falta continua contando na frequência e na lista do Conselho Tutelar. Muda o registro do motivo.'
                }}
              </p>
            </div>

            <div class="field">
              <label for="just-doc">Documento (foto ou PDF)</label>
              <input
                id="just-doc"
                type="file"
                accept="image/*,.pdf"
                (change)="escolherDocumento($event)"
              />
              @if (documento()) {
                <p class="muted small">{{ documento()?.nome }} anexado.</p>
              }
            </div>

            <div class="field">
              <label for="just-obs">Observação (opcional)</label>
              <input
                id="just-obs"
                type="text"
                name="justObs"
                maxlength="160"
                [(ngModel)]="justObservacao"
              />
            </div>
          </form>
          <div class="dlg-f">
            <button class="btn" type="button" (click)="formularioDeJustificativa.set(false)">
              Cancelar
            </button>
            <button
              class="btn primary"
              type="button"
              [disabled]="!justInicio() || !justFim() || salvandoJustificativa()"
              (click)="registrarJustificativa()"
            >
              Registrar
            </button>
          </div>
        </div>
      </dialog>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
  `,
})
export class AlunoPagina {
  readonly id = input.required<string>();

  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);

  protected readonly resultados = RESULTADOS;
  protected readonly motivos = MOTIVOS;
  protected readonly ficha = signal<FichaDoAluno | null>(null);
  protected readonly erro = signal<string | null>(null);

  protected readonly motivo = signal('');
  protected readonly textoDoContato = signal('');
  protected readonly textoDoRegistro = signal('');
  protected readonly publicarNoGrupo = signal(false);
  protected readonly observacao = signal('');
  protected readonly resultado = signal<ResultadoBuscaAtiva>('retornou');

  protected readonly justificadas = signal<JustificativaNaFicha[]>([]);
  protected readonly justInicio = signal('');
  protected readonly justFim = signal('');
  protected readonly justMotivo = signal<MotivoLegal>('atestado');
  protected readonly justObservacao = signal('');
  protected readonly documento = signal<AnexoCriado | null>(null);
  protected readonly diasDoPeriodo = signal<number | null>(null);
  protected readonly avisosDaJustificativa = signal<AvisoDaJustificativa[]>([]);
  protected readonly salvandoJustificativa = signal(false);

  protected readonly formularioDeJustificativa = signal(false);
  protected readonly alunoId = computed(() => Number(this.id()));
  protected readonly podeAcompanhar = computed(() => this.sessao.pode('busca_ativa.abrir'));
  protected readonly podeJustificar = computed(() => this.sessao.pode('justificadas.registrar'));
  protected readonly presenca = computed(() =>
    porcentagem(this.ficha()?.retrato?.percentual_presenca ?? null),
  );

  constructor() {
    effect(() => {
      const id = this.alunoId();
      if (Number.isFinite(id)) {
        void this.carregar(id);
      }
    });
  }

  private async carregar(id: number): Promise<void> {
    try {
      this.ficha.set(await firstValueFrom(this.api.get<FichaDoAluno>(`/alunos/${id}/frequencia`)));
      this.justificadas.set(
        await firstValueFrom(
          this.api.get<JustificativaNaFicha[]>(`/alunos/${id}/faltas-justificadas`),
        ),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui abrir a ficha.');
    }
  }

  protected nomeDoMotivo(motivo: MotivoLegal): string {
    return NOME_DO_MOTIVO[motivo];
  }

  protected saiDaConta(motivo: MotivoLegal): boolean {
    return MOTIVOS_QUE_SAEM_DA_CONTA.includes(motivo);
  }

  protected urlDoDocumento(item: JustificativaNaFicha): string {
    return `${ambiente.urlDaApi}/anexos/${item.documento_anexo_id}`;
  }

  /** RF19 e RF22 - conta os dias letivos e avisa antes de gravar. */
  protected async conferirPeriodo(): Promise<void> {
    if (!this.justInicio() || !this.justFim()) {
      return;
    }
    try {
      const resposta = await firstValueFrom(
        this.api.post<{ dias_letivos: number; avisos: AvisoDaJustificativa[] }>(
          '/faltas-justificadas/conferir',
          { aluno_id: this.alunoId(), inicio: this.justInicio(), fim: this.justFim() },
        ),
      );
      this.diasDoPeriodo.set(resposta.dias_letivos);
      this.avisosDaJustificativa.set(resposta.avisos);
    } catch (erro) {
      this.diasDoPeriodo.set(null);
      this.avisosDaJustificativa.set(
        erro instanceof ErroDeApi ? [{ texto: erro.message, grave: true }] : [],
      );
    }
  }

  protected async escolherDocumento(evento: Event): Promise<void> {
    const entrada = evento.target as HTMLInputElement;
    const arquivo = entrada.files?.[0];
    entrada.value = '';
    if (!arquivo) {
      return;
    }
    try {
      this.documento.set(
        await firstValueFrom(this.api.enviarArquivo<AnexoCriado>('/anexos', arquivo)),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui enviar o documento.');
    }
  }

  protected async registrarJustificativa(): Promise<void> {
    this.salvandoJustificativa.set(true);
    this.erro.set(null);
    try {
      const resposta = await firstValueFrom(
        this.api.post<{
          justificativa: JustificativaNaFicha;
          avisos: AvisoDaJustificativa[];
        }>(`/alunos/${this.alunoId()}/faltas-justificadas`, {
          inicio: this.justInicio(),
          fim: this.justFim(),
          motivo: this.justMotivo(),
          observacao: this.justObservacao().trim() || null,
          documento_anexo_id: this.documento()?.id ?? null,
        }),
      );
      this.avisosDaJustificativa.set(resposta.avisos);
      this.justInicio.set('');
      this.justFim.set('');
      this.justObservacao.set('');
      this.documento.set(null);
      this.diasDoPeriodo.set(null);
      this.formularioDeJustificativa.set(false);
      await this.carregar(this.alunoId());
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui registrar.');
    } finally {
      this.salvandoJustificativa.set(false);
    }
  }

  protected quandoFoi(iso: string): string {
    return quando(iso);
  }

  protected abrirJustificativa(): void {
    this.formularioDeJustificativa.set(true);
  }

  protected severidade(valor: string): string {
    return valor === 'grave' ? 'critical' : 'warning';
  }

  protected iconeDaSeveridade(valor: string): string {
    return valor === 'grave' ? 'alertc' : 'alert';
  }

  protected totalJustificado(): number {
    return this.justificadas().reduce((soma, item) => soma + item.dias_letivos, 0);
  }

  protected totalCompensado(): number {
    return this.justificadas()
      .filter((item) => item.sai_da_conta)
      .reduce((soma, item) => soma + item.dias_letivos, 0);
  }

  protected data(iso: string): string {
    return dataCurta(iso);
  }

  protected porcentagem(valor: number | null): string {
    return porcentagem(valor);
  }

  /** Decimal como se escreve em português: 13,5 e não 13.5. */
  protected numero(valor: number | null | undefined): string {
    if (valor === null || valor === undefined) {
      return '—';
    }
    return Number.isInteger(valor) ? String(valor) : valor.toFixed(1).replace('.', ',');
  }

  protected nomeDoAlerta(tipo: string): string {
    const nomes: Record<string, string> = {
      reprovacao_por_falta: 'Risco de reprovação por falta',
      conselho_tutelar: 'Caso para o Conselho Tutelar',
      busca_ativa: 'Busca ativa',
      pe_de_meia: 'Pé-de-Meia bloqueado',
      media: 'Média abaixo do limite',
    };
    return nomes[tipo] ?? tipo;
  }

  protected nomeDoResultado(resultado: ResultadoBuscaAtiva): string {
    return NOME_DO_RESULTADO[resultado];
  }

  protected altura(percentual: number | null): number {
    return percentual === null ? 2 : Math.max(percentual * 100, 2);
  }

  protected descreverEvolucao(): string {
    const pontos = this.ficha()?.evolucao ?? [];
    return pontos
      .map((ponto, posicao) => `${posicao + 1}: ${porcentagem(ponto.percentual)}`)
      .join(', ');
  }

  protected async abrirBusca(): Promise<void> {
    try {
      await firstValueFrom(
        this.api.post('/buscas-ativas', {
          aluno_id: this.alunoId(),
          motivo: this.motivo().trim() || null,
        }),
      );
      this.motivo.set('');
      await this.carregar(this.alunoId());
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui abrir.');
    }
  }

  protected async registrarContato(): Promise<void> {
    const busca = this.ficha()?.busca_ativa;
    if (!busca) {
      return;
    }
    try {
      await firstValueFrom(
        this.api.post(`/buscas-ativas/${busca.id}/registros`, { texto: this.textoDoContato() }),
      );
      this.textoDoContato.set('');
      await this.carregar(this.alunoId());
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui registrar.');
    }
  }

  protected async encerrar(): Promise<void> {
    const busca = this.ficha()?.busca_ativa;
    if (!busca) {
      return;
    }
    try {
      await firstValueFrom(
        this.api.patch(`/buscas-ativas/${busca.id}`, {
          resultado: this.resultado(),
          observacao: this.observacao().trim() || null,
        }),
      );
      this.observacao.set('');
      await this.carregar(this.alunoId());
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui encerrar.');
    }
  }

  protected async registrar(): Promise<void> {
    try {
      await firstValueFrom(
        this.api.post(`/alunos/${this.alunoId()}/registros`, {
          tipo: 'observacao',
          texto: this.textoDoRegistro(),
          publicar_no_grupo: this.publicarNoGrupo(),
        }),
      );
      this.textoDoRegistro.set('');
      this.publicarNoGrupo.set(false);
      await this.carregar(this.alunoId());
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui anotar.');
    }
  }
}
