import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from '../nucleo/api';
import { ambiente } from '../../ambiente/ambiente';
import { dataCurta, desdeQuando, porcentagem } from '../nucleo/formato';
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
  imports: [FormsModule, RouterLink],
  template: `
    <header class="topo">
      <a routerLink="/frequencia" class="voltar" aria-label="Voltar">‹</a>
      <div>
        <h1>{{ ficha()?.aluno?.nome ?? 'Aluno' }}</h1>
        <p class="detalhe">
          {{ ficha()?.turma?.nome_exibicao ?? 'sem turma' }} · matrícula
          {{ ficha()?.aluno?.matricula }}
          @if (ficha()?.aluno?.participa_pe_de_meia) {
            · Pé-de-Meia
          }
        </p>
      </div>
    </header>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }

    @let dados = ficha();
    @if (!dados) {
      <p class="vazio">Carregando…</p>
    } @else {
      @if (dados.retrato) {
        <section class="numeros">
          <article class="numero destaque">
            <p class="valor">{{ presenca() }}</p>
            <p class="rotulo">Frequência</p>
          </article>
          <article class="numero">
            <p class="valor">{{ dados.retrato.faltas ?? '—' }}</p>
            <p class="rotulo">Faltas no ano</p>
          </article>
          <article class="numero">
            <p class="valor">{{ dados.retrato.dias_letivos ?? '—' }}</p>
            <p class="rotulo">Dias letivos</p>
          </article>
          <article class="numero">
            <p class="valor">{{ dados.retrato.faltas_justificadas_importadas ?? 0 }}</p>
            <p class="rotulo">Justificadas</p>
          </article>
          <article class="numero">
            <p class="valor">{{ dados.retrato.faltas_seguidas ?? 0 }}</p>
            <p class="rotulo">Faltas seguidas</p>
          </article>
          <article class="numero">
            <p class="valor">{{ numero(dados.retrato.media) }}</p>
            <p class="rotulo">Média parcial</p>
          </article>
        </section>

        @if (dados.limite_conselho_tutelar) {
          <p class="ajuda">
            O limite para comunicar o Conselho Tutelar nesta turma é de
            {{ numero(dados.limite_conselho_tutelar) }} faltas (7,5% dos dias letivos).
          </p>
        }
      } @else {
        <p class="vazio">Sem dados de frequência importados para este aluno.</p>
      }

      @if (dados.alertas.length) {
        <h2 class="titulo-da-secao">Alertas</h2>
        <ul class="lista">
          @for (alerta of dados.alertas; track alerta.tipo) {
            <li class="cartao alerta-item" [class.grave]="alerta.severidade === 'grave'">
              <strong>{{ nomeDoAlerta(alerta.tipo) }}</strong>
              <p class="explicacao">{{ alerta.explicacao }}</p>
              <p class="ajuda">aberto {{ quando(alerta.aberto_em) }}</p>
            </li>
          }
        </ul>
      }

      @if (dados.evolucao.length > 1) {
        <h2 class="titulo-da-secao">Como veio ao longo do ano</h2>
        <div class="evolucao" role="img" [attr.aria-label]="descreverEvolucao()">
          @for (ponto of dados.evolucao; track $index) {
            <span
              class="coluna"
              [style.height.%]="altura(ponto.percentual)"
              [title]="porcentagem(ponto.percentual)"
            ></span>
          }
        </div>
        <p class="ajuda">Cada coluna é uma importação, da mais antiga para a mais recente.</p>
      }

      <h2 class="titulo-da-secao">Busca ativa</h2>
      @if (dados.busca_ativa && dados.busca_ativa.situacao !== 'encerrada') {
        <section class="cartao">
          <p>
            Aberta {{ quando(dados.busca_ativa.aberta_em) }}
            @if (dados.busca_ativa.motivo) {
              — {{ dados.busca_ativa.motivo }}
            }
          </p>
          @if (podeAcompanhar()) {
            <form (ngSubmit)="registrarContato()">
              <div class="campo">
                <label for="contato">Registrar contato com a família</label>
                <textarea
                  id="contato"
                  name="contato"
                  rows="2"
                  [(ngModel)]="textoDoContato"
                ></textarea>
              </div>
              <button type="submit" [disabled]="!textoDoContato().trim()">Registrar</button>
            </form>

            <details class="encerrar">
              <summary>Encerrar busca ativa</summary>
              <div class="campo">
                <label for="resultado">Como terminou</label>
                <select id="resultado" name="resultado" [(ngModel)]="resultado">
                  @for (opcao of resultados; track opcao) {
                    <option [value]="opcao">{{ nomeDoResultado(opcao) }}</option>
                  }
                </select>
              </div>
              <div class="campo">
                <label for="observacao">Observação</label>
                <textarea
                  id="observacao"
                  name="observacao"
                  rows="2"
                  [(ngModel)]="observacao"
                ></textarea>
              </div>
              <button type="button" class="perigo" (click)="encerrar()">Encerrar</button>
            </details>
          }
        </section>
      } @else if (podeAcompanhar()) {
        <section class="cartao">
          <p class="ajuda">Nenhuma busca ativa aberta para este aluno.</p>
          <div class="campo">
            <label for="motivo">Motivo</label>
            <input
              id="motivo"
              name="motivo"
              [(ngModel)]="motivo"
              placeholder="5 dias seguidos sem vir"
            />
          </div>
          <button type="button" (click)="abrirBusca()">Abrir busca ativa</button>
        </section>
      } @else {
        <p class="ajuda">Nenhuma busca ativa aberta.</p>
      }

      <h2 class="titulo-da-secao">Faltas justificadas</h2>
      @if (avisosDaJustificativa().length) {
        @for (aviso of avisosDaJustificativa(); track $index) {
          <p class="aviso" [class.erro]="aviso.grave" [class.atencao]="!aviso.grave">
            {{ aviso.texto }}
          </p>
        }
      }

      @if (podeJustificar()) {
        <details class="cartao">
          <summary>Registrar falta justificada</summary>
          <form (ngSubmit)="registrarJustificativa()">
            <div class="duas">
              <div class="campo">
                <label for="just-inicio">De</label>
                <input
                  id="just-inicio"
                  name="justInicio"
                  type="date"
                  [(ngModel)]="justInicio"
                  (ngModelChange)="conferirPeriodo()"
                />
              </div>
              <div class="campo">
                <label for="just-fim">Até</label>
                <input
                  id="just-fim"
                  name="justFim"
                  type="date"
                  [(ngModel)]="justFim"
                  (ngModelChange)="conferirPeriodo()"
                />
              </div>
            </div>

            @if (diasDoPeriodo() !== null) {
              <p class="ajuda">
                O período tem <strong>{{ diasDoPeriodo() }}</strong> dias letivos, pelo calendário
                da escola.
              </p>
            }

            <div class="campo">
              <label for="just-motivo">Motivo</label>
              <select id="just-motivo" name="justMotivo" [(ngModel)]="justMotivo">
                @for (motivo of motivos; track motivo) {
                  <option [value]="motivo">{{ nomeDoMotivo(motivo) }}</option>
                }
              </select>
              @if (saiDaConta(justMotivo())) {
                <p class="ajuda">Esta hipótese tira a falta da conta de frequência (RN07).</p>
              } @else {
                <p class="ajuda">
                  Atenção: justificar não apaga a falta. Ela continua contando na frequência.
                </p>
              }
            </div>

            <div class="campo">
              <label for="just-observacao">Observação</label>
              <textarea
                id="just-observacao"
                name="justObservacao"
                rows="2"
                [(ngModel)]="justObservacao"
              ></textarea>
            </div>

            <label class="area-de-documento">
              <input
                type="file"
                (change)="escolherDocumento($event)"
                accept="image/*,application/pdf"
              />
              <span>{{ documento() ? documento()!.nome : 'Anexar atestado ou documento' }}</span>
            </label>

            <button
              type="submit"
              [disabled]="!justInicio() || !justFim() || salvandoJustificativa()"
            >
              Registrar
            </button>
          </form>
        </details>
      }

      @if (justificadas().length === 0) {
        <p class="vazio">Nenhuma falta justificada registrada.</p>
      } @else {
        <ul class="lista">
          @for (item of justificadas(); track item.id) {
            <li class="cartao" [class.sai-da-conta]="item.sai_da_conta">
              <div class="cabecalho-da-justificativa">
                <strong>{{ data(item.inicio) }} a {{ data(item.fim) }}</strong>
                <span class="etiqueta">{{ item.dias_letivos }} dias letivos</span>
              </div>
              @if (item.motivo_em_palavras) {
                <p class="motivo">{{ item.motivo_em_palavras }}</p>
              }
              @if (item.base_legal) {
                <p class="ajuda">Sai da conta de frequência — {{ item.base_legal }}.</p>
              } @else if (!item.sai_da_conta) {
                <p class="ajuda">A falta continua contando na frequência.</p>
              }
              @if (item.exige_atividades) {
                <p class="ajuda">É preciso preparar atividades para o aluno fazer em casa.</p>
              }
              @if (item.observacao) {
                <p class="observacao">{{ item.observacao }}</p>
              }
              @if (item.documento_anexo_id) {
                <a class="documento" [href]="urlDoDocumento(item)" target="_blank" rel="noopener">
                  📎 ver documento
                </a>
              }
              <p class="ajuda">
                registrado por {{ item.criado_por ?? 'alguém' }} · {{ quando(item.criado_em) }}
              </p>
            </li>
          }
        </ul>
      }

      <h2 class="titulo-da-secao">Histórico</h2>
      <form class="cartao" (ngSubmit)="registrar()">
        <div class="campo">
          <label for="registro">Anotar algo sobre o aluno</label>
          <textarea id="registro" name="registro" rows="2" [(ngModel)]="textoDoRegistro"></textarea>
        </div>
        <label class="opcao">
          <input type="checkbox" name="publicar" [(ngModel)]="publicarNoGrupo" />
          <span>Avisar o grupo da turma</span>
        </label>
        <button type="submit" [disabled]="!textoDoRegistro().trim()">Anotar</button>
      </form>

      @if (dados.historico.length === 0) {
        <p class="vazio">Nada registrado ainda.</p>
      } @else {
        <ul class="lista historico">
          @for (registro of dados.historico; track registro.id) {
            <li class="cartao">
              <p class="texto">{{ registro.texto }}</p>
              <p class="ajuda">
                {{ registro.autor?.nome ?? 'Sistema' }} · {{ quando(registro.criado_em) }} ·
                {{ registro.tipo }}
              </p>
            </li>
          }
        </ul>
      }
    }
  `,
  styles: `
    .topo {
      display: flex;
      align-items: flex-start;
      gap: 0.3rem;
      margin-bottom: 1rem;
    }

    .voltar {
      font-size: 1.6rem;
      line-height: 1;
      text-decoration: none;
      color: var(--texto);
    }

    h1 {
      font-size: 1.3rem;
      margin: 0;
    }

    .detalhe {
      margin: 0;
      font-size: 0.82rem;
      color: var(--texto-suave);
    }

    .numeros {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(96px, 1fr));
      gap: 0.5rem;
      margin-bottom: 0.5rem;
    }

    .numero {
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
      padding: 0.6rem;
      text-align: center;
    }

    .numero.destaque {
      background: var(--primaria);
      color: var(--primaria-contraste);
      border-color: transparent;
    }

    .valor {
      margin: 0;
      font-size: 1.35rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }

    .rotulo {
      margin: 0;
      font-size: 0.72rem;
      color: var(--texto-suave);
    }

    .numero.destaque .rotulo {
      color: color-mix(in srgb, var(--primaria-contraste) 80%, transparent);
    }

    .titulo-da-secao {
      margin: 1.5rem 0 0.75rem;
    }

    .alerta-item {
      border-left: 4px solid var(--atencao);
    }

    .alerta-item.grave {
      border-left-color: var(--alerta);
    }

    .explicacao {
      margin: 0.25rem 0;
      font-size: 0.88rem;
    }

    .evolucao {
      display: flex;
      align-items: flex-end;
      gap: 3px;
      height: 90px;
      padding: 0.5rem;
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      border-radius: var(--raio);
    }

    .coluna {
      flex: 1;
      min-height: 3px;
      background: var(--primaria);
      border-radius: 3px 3px 0 0;
    }

    .opcao {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      margin-bottom: 0.75rem;
      font-weight: 500;
      color: var(--texto);
    }

    .opcao input {
      width: auto;
      min-height: auto;
      accent-color: var(--primaria);
    }

    .encerrar {
      margin-top: 1rem;
      border-top: 1px solid var(--borda);
      padding-top: 0.75rem;
    }

    .encerrar summary {
      cursor: pointer;
      font-weight: 600;
      color: var(--alerta);
    }

    .duas {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.6rem;
    }

    .area-de-documento {
      display: grid;
      place-items: center;
      padding: 0.9rem;
      margin-bottom: 1rem;
      border: 2px dashed var(--borda);
      border-radius: var(--raio);
      cursor: pointer;
      color: var(--texto-suave);
      font-weight: 600;
      font-size: 0.88rem;
    }

    .area-de-documento input {
      display: none;
    }

    .cabecalho-da-justificativa {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      margin-bottom: 0.3rem;
    }

    li.cartao.sai-da-conta {
      border-left: 4px solid var(--sucesso);
    }

    .motivo {
      margin: 0 0 0.2rem;
      font-weight: 600;
    }

    .observacao {
      margin: 0.3rem 0;
      white-space: pre-wrap;
      font-size: 0.9rem;
    }

    .documento {
      display: inline-block;
      margin: 0.3rem 0;
      font-size: 0.88rem;
    }

    .historico .texto {
      margin: 0 0 0.2rem;
      white-space: pre-wrap;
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
      await this.carregar(this.alunoId());
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui registrar.');
    } finally {
      this.salvandoJustificativa.set(false);
    }
  }

  protected quando(iso: string): string {
    return desdeQuando(iso);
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
