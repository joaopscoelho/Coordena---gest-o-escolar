import {
  AfterViewChecked,
  Component,
  ElementRef,
  computed,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { ambiente } from '../../ambiente/ambiente';
import { Api, ErroDeApi } from '../nucleo/api';
import { Avisos } from '../nucleo/avisos';
import { corDoAvatar, horaCurta, iniciais, rotuloDoDia, tamanhoDeArquivo } from '../nucleo/formato';
import {
  AnexoCriado,
  Aluno,
  Comunicado,
  ConversaDetalhe,
  LeiturasDoComunicado,
  Mensagem,
} from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { TempoReal } from '../nucleo/tempo-real';
import { Icone } from '../ui/icone';

const EXTENSAO: Record<string, [string, string]> = {
  doc: ['doc', 'DOC'],
  docx: ['doc', 'DOC'],
  odt: ['doc', 'DOC'],
  xls: ['sheet', 'XLS'],
  xlsx: ['sheet', 'XLS'],
  ods: ['sheet', 'XLS'],
  pdf: ['pdf', 'PDF'],
  ppt: ['slides', 'PPT'],
  pptx: ['slides', 'PPT'],
  csv: ['csv', 'CSV'],
};

const TIPO_DE_REGISTRO: Record<string, string> = {
  observacao: 'Observação',
  contato: 'Contato com a família',
  ocorrencia: 'Ocorrência',
  busca_ativa: 'Busca ativa',
  falta_justificada: 'Falta justificada',
  exercicios_domiciliares: 'Exercícios domiciliares',
};

@Component({
  selector: 'co-conversa',
  imports: [FormsModule, RouterLink, Icone],
  template: `
    <section class="main">
      <header class="chat-head">
        <a class="icon-btn chat-back" routerLink="/conversas" aria-label="Voltar para as conversas">
          <co-i nome="back" />
        </a>
        <span class="avatar sm grp" [attr.data-c]="corDaConversa()" aria-hidden="true">
          <co-i [nome]="iconeDaConversa()" />
        </span>
        <div class="t">
          <h2>{{ conversa()?.titulo ?? 'Conversa' }}</h2>
          <p [class.typing]="!!digitando()">{{ subtitulo() }}</p>
        </div>
        <button
          class="icon-btn"
          type="button"
          aria-label="Detalhes da conversa"
          title="Detalhes da conversa"
          (click)="info.set(true)"
        >
          <co-i nome="info" />
        </button>
      </header>

      <div class="chat-scroll" #painel role="log" aria-label="Mensagens">
        <div class="notice">
          <co-i nome="info" tam="sm" />
          <span>{{ recadoDaConversa() }}</span>
        </div>

        @if (erro()) {
          <div class="warnbox" role="alert"><co-i nome="alert" tam="sm" />{{ erro() }}</div>
        }

        @if (temMais()) {
          <div class="day-sep">
            <button class="btn sm" type="button" (click)="carregarAnteriores()">
              Ver mensagens anteriores
            </button>
          </div>
        }

        @for (mensagem of mensagens(); track mensagem.id; let i = $index) {
          @if (abreDia(i)) {
            <div class="day-sep">
              <span>{{ rotuloDoDia(mensagem.criada_em) }}</span>
            </div>
          }

          @if (mensagem.tipo === 'sistema') {
            <div class="sysmsg">
              <span>{{ mensagem.conteudo_json.texto }}</span>
            </div>
          } @else if (mensagem.tipo === 'alerta') {
            <div class="msg">
              <div class="bubble" style="max-width: min(600px, 94%)">
                <div class="sender">Alertas de frequência<small>mensagem automática</small></div>
                <div class="acard" style="padding: 4px 0 6px">
                  <co-i nome="alert" [extra]="'s-ico serious'" />
                  <div>
                    <div>{{ mensagem.conteudo_json.texto }}</div>
                    <div style="margin-top: 8px">
                      <a class="btn sm" routerLink="/frequencia">Ver na aba Frequência</a>
                    </div>
                  </div>
                </div>
                <span class="meta">{{ hora(mensagem.criada_em) }}</span>
              </div>
            </div>
          } @else {
            <div class="msg" [class.me]="minha(mensagem)" [class.cont]="continuacao(i)">
              <div class="bubble">
                @if (mostrarAutor(i)) {
                  <div class="sender">
                    {{ mensagem.autor?.nome ?? 'Coordena' }}
                  </div>
                }

                @if (mensagem.tipo === 'comunicado' && mensagem.comunicado) {
                  <div class="card-in">
                    <div class="ccard">
                      <span class="eyebrow"
                        ><co-i nome="mega" tam="sm" />Comunicado da direção</span
                      >
                      <h3>{{ mensagem.comunicado.titulo }}</h3>
                      <p class="txt">{{ mensagem.conteudo_json.texto }}</p>
                      @if (mensagem.comunicado.prazo) {
                        <span class="prazo"
                          ><co-i nome="cal" tam="sm" />Prazo: {{ mensagem.comunicado.prazo }}</span
                        >
                      }
                    </div>
                    @if (podePublicarComunicado()) {
                      <div class="ccard-foot">
                        <span class="meter">
                          <span class="bar"
                            ><i [style.width.%]="porcentagemLida(mensagem)"></i
                          ></span>
                          {{ confirmacoes(mensagem) }} de {{ totalDePessoas(mensagem) }} confirmaram
                        </span>
                        <button class="btn sm" type="button" (click)="verQuemFalta(mensagem)">
                          Ver quem falta
                        </button>
                      </div>
                    } @else if (mensagem.comunicado.pede_confirmacao) {
                      <div class="ccard-foot">
                        @if (jaConfirmei(mensagem)) {
                          <span class="okaccess"
                            ><co-i nome="check2" tam="sm" />Você confirmou a leitura</span
                          >
                        } @else {
                          <span class="meter"
                            >{{ confirmacoes(mensagem) }} de {{ totalDePessoas(mensagem) }} já
                            confirmaram</span
                          >
                          <button
                            class="btn sm primary"
                            type="button"
                            (click)="confirmarLeitura(mensagem)"
                          >
                            <co-i nome="check" tam="sm" />Confirmar leitura
                          </button>
                        }
                      </div>
                    }
                  </div>
                } @else if (mensagem.tipo === 'anexo') {
                  <div class="card-in">
                    <div class="fcard">
                      <span class="ficon" [class]="classeDoIcone(mensagem)" aria-hidden="true">{{
                        rotuloDoIcone(mensagem)
                      }}</span>
                      <div class="ft">
                        <b>{{ mensagem.conteudo_json.nome }}</b>
                        <small>{{ tamanho(mensagem) }}</small>
                      </div>
                    </div>
                    <div class="fcard-foot">
                      <a
                        class="btn sm"
                        [href]="urlDoAnexo(mensagem)"
                        target="_blank"
                        rel="noopener"
                      >
                        <co-i nome="ext" tam="sm" />Abrir
                      </a>
                    </div>
                  </div>
                  @if (mensagem.conteudo_json.texto) {
                    <div class="txt">{{ mensagem.conteudo_json.texto }}</div>
                  }
                } @else if (mensagem.tipo === 'registro') {
                  <div class="card-in">
                    <div class="rcard">
                      <span class="eyebrow"
                        ><co-i nome="note" tam="sm" />Registro ·
                        {{ nomeDoRegistro(mensagem) }}</span
                      >
                      <b>{{ mensagem.conteudo_json.aluno_nome }}</b>
                      <span class="txt">{{ mensagem.conteudo_json.texto }}</span>
                      @if (mensagem.conteudo_json.aluno_id) {
                        <div>
                          <a
                            class="btn sm"
                            [routerLink]="['/alunos', mensagem.conteudo_json.aluno_id]"
                            >Abrir ficha</a
                          >
                        </div>
                      }
                    </div>
                  </div>
                } @else {
                  <div class="txt">{{ mensagem.conteudo_json.texto }}</div>
                }

                <span class="meta">
                  {{ hora(mensagem.criada_em) }}
                  @if (minha(mensagem)) {
                    <span
                      class="ticks"
                      [class.read]="todosLeram(mensagem)"
                      [title]="recibo(mensagem)"
                    >
                      <co-i [nome]="todosLeram(mensagem) ? 'check2' : 'check'" tam="sm" />
                    </span>
                  }
                </span>
              </div>
            </div>
          }
        }
      </div>

      @if (conversa()?.so_direcao_publica && !podePublicarComunicado()) {
        <div class="readonly-bar">
          <span style="display: inline-flex; gap: 8px; align-items: center">
            <co-i nome="lock" tam="sm" />
            Só a direção publica neste canal. Para responder, use a Sala dos professores ou fale
            direto com a direção.
          </span>
        </div>
      } @else if (conversa()?.so_direcao_publica) {
        <div class="readonly-bar">
          <span
            >Você publica comunicados neste canal. Cada um pode pedir confirmação de leitura.</span
          >
          <button class="btn primary sm" type="button" (click)="novoComunicado.set(true)">
            <co-i nome="plus" tam="sm" />Novo comunicado
          </button>
        </div>
      } @else {
        <form class="composer" (ngSubmit)="enviar()">
          @if (anexoEscolhido()) {
            <span class="st info" style="align-self: center">
              <co-i nome="clip" />{{ anexoEscolhido()?.nome }}
              <button
                type="button"
                class="link"
                style="color: inherit"
                (click)="anexoEscolhido.set(null)"
              >
                tirar
              </button>
            </span>
          }
          <button
            class="icon-btn"
            type="button"
            aria-label="Anexar arquivo"
            title="Anexar arquivo"
            (click)="arquivo.click()"
          >
            <co-i nome="clip" />
          </button>
          <input
            #arquivo
            type="file"
            class="sr"
            tabindex="-1"
            aria-hidden="true"
            (change)="escolherArquivo($event)"
          />
          <label class="sr" for="mensagem-nova">Mensagem</label>
          <textarea
            id="mensagem-nova"
            name="texto"
            rows="1"
            placeholder="Escreva uma mensagem"
            [(ngModel)]="texto"
            (ngModelChange)="avisarQueDigita()"
            (keydown.enter)="enviarComEnter($event)"
          ></textarea>
          <button class="send" type="submit" aria-label="Enviar" [disabled]="!podeEnviar()">
            <co-i nome="send" />
          </button>
        </form>
      }
    </section>

    @if (info()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>{{ conversa()?.titulo }}</h2>
              <p>{{ descricaoDoTipo() }}</p>
            </div>
            <button class="icon-btn" type="button" aria-label="Fechar" (click)="info.set(false)">
              <co-i nome="x" />
            </button>
          </div>
          <div class="dlg-b">
            <div class="field">
              <span class="lab">Pessoas ({{ conversa()?.membros?.length ?? 0 }})</span>
              <ul class="vlist">
                @for (pessoa of conversa()?.membros ?? []; track pessoa.id) {
                  <li>
                    <span class="avatar xs" [attr.data-c]="cor(pessoa.nome)" aria-hidden="true">{{
                      sigla(pessoa.nome)
                    }}</span>
                    <span
                      >{{ pessoa.nome }} <span class="muted">· {{ pessoa.email }}</span></span
                    >
                  </li>
                }
              </ul>
            </div>
            <div class="info-strip">
              <co-i nome="info" tam="sm" />
              <span>{{ explicacaoDosMembros() }}</span>
            </div>
            <label class="check">
              <input
                type="checkbox"
                [checked]="conversa()?.silenciada"
                (change)="alternarSilencio()"
              />
              <span>Silenciar os avisos desta conversa</span>
            </label>
          </div>
        </div>
      </dialog>
    }

    @if (leituras()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Confirmações de leitura</h2>
              <p>{{ leituras()?.titulo }}</p>
            </div>
            <button class="icon-btn" type="button" aria-label="Fechar" (click)="leituras.set(null)">
              <co-i nome="x" />
            </button>
          </div>
          <div class="dlg-b">
            <ul class="vlist">
              @for (pessoa of leituras()?.confirmaram ?? []; track pessoa.usuario_id) {
                <li>
                  <span style="flex: 1">{{ pessoa.nome }}</span>
                  <span class="okaccess"><co-i nome="check2" tam="sm" />Confirmou</span>
                </li>
              }
              @for (pessoa of leituras()?.faltam ?? []; track pessoa.usuario_id) {
                <li>
                  <span style="flex: 1">{{ pessoa.nome }}</span>
                  <span class="muted">Ainda não</span>
                </li>
              }
            </ul>
          </div>
          <div class="dlg-f">
            <button class="btn" type="button" (click)="leituras.set(null)">Fechar</button>
            @if ((leituras()?.faltam ?? []).length) {
              <button class="btn primary" type="button" (click)="lembrar()">
                <co-i nome="bell" tam="sm" />Lembrar {{ (leituras()?.faltam ?? []).length }} pessoas
              </button>
            }
          </div>
        </div>
      </dialog>
    }

    @if (novoComunicado()) {
      <dialog class="dlg" open>
        <div class="dlg-in">
          <div class="dlg-h">
            <div>
              <h2>Novo comunicado</h2>
              <p>Vai para toda a equipe no canal Comunicados da direção.</p>
            </div>
            <button
              class="icon-btn"
              type="button"
              aria-label="Fechar"
              (click)="novoComunicado.set(false)"
            >
              <co-i nome="x" />
            </button>
          </div>
          <form class="dlg-b" (ngSubmit)="publicar()">
            <div class="field">
              <label for="com-titulo">Título</label>
              <input
                id="com-titulo"
                type="text"
                name="comTitulo"
                maxlength="120"
                [(ngModel)]="comTitulo"
              />
            </div>
            <div class="field">
              <label for="com-texto">Texto</label>
              <textarea id="com-texto" name="comTexto" [(ngModel)]="comTexto"></textarea>
            </div>
            <div class="field">
              <label for="com-prazo">Prazo (opcional)</label>
              <input id="com-prazo" type="date" name="comPrazo" [(ngModel)]="comPrazo" />
            </div>
            <label class="check">
              <input type="checkbox" name="comPede" [(ngModel)]="comPede" />
              <span>Pedir confirmação de leitura</span>
            </label>
            <label class="check">
              <input type="checkbox" name="comUrgente" [(ngModel)]="comUrgente" />
              <span>Urgente: chega mesmo no horário de silêncio</span>
            </label>
          </form>
          <div class="dlg-f">
            <button class="btn" type="button" (click)="novoComunicado.set(false)">Cancelar</button>
            <button
              class="btn primary"
              type="button"
              [disabled]="!comTitulo().trim() || !comTexto().trim() || enviando()"
              (click)="publicar()"
            >
              <co-i nome="send" tam="sm" />Publicar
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
export class Conversa implements AfterViewChecked {
  /** Vem da rota, por binding de parâmetro. */
  readonly id = input.required<string>();

  private readonly api = inject(Api);
  private readonly sessao = inject(Sessao);
  private readonly tempoReal = inject(TempoReal);
  private readonly avisos = inject(Avisos);
  private readonly painel = viewChild<ElementRef<HTMLElement>>('painel');

  protected readonly conversa = signal<ConversaDetalhe | null>(null);
  protected readonly mensagens = signal<Mensagem[]>([]);
  protected readonly alunos = signal<Aluno[]>([]);
  protected readonly erro = signal<string | null>(null);
  protected readonly enviando = signal(false);
  protected readonly temMais = signal(false);
  protected readonly digitando = signal<string | null>(null);
  protected readonly info = signal(false);
  protected readonly leituras = signal<LeiturasDoComunicado | null>(null);

  protected readonly texto = signal('');
  protected readonly anexoEscolhido = signal<AnexoCriado | null>(null);

  protected readonly novoComunicado = signal(false);
  protected readonly comTitulo = signal('');
  protected readonly comTexto = signal('');
  protected readonly comPrazo = signal('');
  protected readonly comPede = signal(true);
  protected readonly comUrgente = signal(false);

  /** Estado de confirmação de cada comunicado, por id da mensagem. */
  private readonly comunicados = signal<Map<number, Comunicado>>(new Map());

  private descerDepoisDeRenderizar = false;
  private avisoDeDigitacao?: ReturnType<typeof setTimeout>;
  private limpezaDoDigitando?: ReturnType<typeof setTimeout>;

  protected readonly conversaId = computed(() => Number(this.id()));

  protected readonly podePublicarComunicado = computed(
    () => this.sessao.usuario()?.perfil === 'direcao',
  );

  protected readonly podeEnviar = computed(() => !!this.texto().trim() || !!this.anexoEscolhido());

  protected readonly iconeDaConversa = computed(() => {
    const tipo = this.conversa()?.tipo;
    if (tipo === 'canal') return 'mega';
    if (tipo === 'turma') return 'book';
    if (tipo === 'individual') return 'user';
    return 'users';
  });

  protected readonly corDaConversa = computed(() => {
    const conversa = this.conversa();
    if (!conversa) return 3;
    if (conversa.tipo === 'canal') return 1;
    if (conversa.tipo === 'turma') return 5;
    if (conversa.tipo === 'individual') return corDoAvatar(conversa.titulo);
    return 3;
  });

  protected readonly subtitulo = computed(() => {
    const digitando = this.digitando();
    if (digitando) {
      return `${digitando} está digitando…`;
    }
    const conversa = this.conversa();
    if (!conversa) {
      return '';
    }
    if (conversa.tipo === 'canal') {
      return `Canal oficial · só a direção publica · ${conversa.membros.length} pessoas`;
    }
    if (conversa.tipo === 'individual') {
      return conversa.membros.find((m) => m.id !== this.sessao.usuario()?.id)?.email ?? '';
    }
    return conversa.membros
      .map((m) => (m.id === this.sessao.usuario()?.id ? 'Você' : m.nome.split(' ')[0]))
      .join(', ');
  });

  protected readonly recadoDaConversa = computed(() =>
    this.conversa()?.tipo === 'canal'
      ? 'Neste canal só a direção publica. Cada comunicado pode pedir confirmação de leitura, e a direção vê quem já leu.'
      : 'As mensagens ficam no servidor da escola, separadas do WhatsApp pessoal. Alunos e famílias não participam destas conversas.',
  );

  protected readonly descricaoDoTipo = computed(() => {
    const tipo = this.conversa()?.tipo;
    if (tipo === 'canal') return 'Canal oficial da direção';
    if (tipo === 'turma') return 'Grupo da equipe da turma (sem alunos)';
    if (tipo === 'individual') return 'Conversa individual';
    return 'Grupo da equipe';
  });

  protected readonly explicacaoDosMembros = computed(() =>
    this.conversa()?.tipo === 'turma'
      ? 'O grupo da turma vem da lista de professores que a escola cadastra. Quando muda a atribuição de aulas, o grupo muda junto.'
      : 'Quem participa de cada grupo é definido pela direção no app.',
  );

  constructor() {
    this.tempoReal.ligar();

    this.tempoReal.ao('mensagem.nova', (dados) => {
      if (dados['conversa_id'] === this.conversaId()) {
        void this.recarregarMensagens();
      }
    });
    this.tempoReal.ao('mensagem.status', (dados) => {
      if (dados['conversa_id'] === this.conversaId()) {
        void this.recarregarMensagens();
      }
    });
    this.tempoReal.ao('digitando', (dados) => {
      if (dados['conversa_id'] !== this.conversaId()) {
        return;
      }
      this.digitando.set(String(dados['nome'] ?? '').split(' ')[0]);
      clearTimeout(this.limpezaDoDigitando);
      this.limpezaDoDigitando = setTimeout(() => this.digitando.set(null), 4000);
    });

    effect(() => {
      const conversaId = this.conversaId();
      if (Number.isFinite(conversaId)) {
        void this.abrir(conversaId);
      }
    });
  }

  ngAfterViewChecked(): void {
    if (this.descerDepoisDeRenderizar) {
      this.descerDepoisDeRenderizar = false;
      const painel = this.painel()?.nativeElement;
      if (painel) {
        painel.scrollTop = painel.scrollHeight;
      }
    }
  }

  private async abrir(conversaId: number): Promise<void> {
    try {
      const conversa = await firstValueFrom(
        this.api.get<ConversaDetalhe>(`/conversas/${conversaId}`),
      );
      this.conversa.set(conversa);
      await this.recarregarMensagens();
      await firstValueFrom(this.api.post(`/conversas/${conversaId}/leitura`));
      await this.avisos.contar();

      if (conversa.turma) {
        this.alunos.set(
          await firstValueFrom(this.api.get<Aluno[]>(`/alunos?turma=${conversa.turma.id}`)),
        );
      }
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui abrir esta conversa.');
    }
  }

  private async recarregarMensagens(): Promise<void> {
    const lista = await firstValueFrom(
      this.api.get<Mensagem[]>(`/conversas/${this.conversaId()}/mensagens?limite=50`),
    );
    this.temMais.set(lista.length >= 50);
    this.mensagens.set(lista);
    this.descerDepoisDeRenderizar = true;
    if (lista.some((mensagem) => mensagem.tipo === 'comunicado')) {
      await this.carregarComunicados();
    }
  }

  /** O estado de confirmação de cada comunicado vem da lista de comunicados. */
  private async carregarComunicados(): Promise<void> {
    try {
      const lista = await firstValueFrom(this.api.get<Comunicado[]>('/comunicados'));
      this.comunicados.set(new Map(lista.map((item) => [item.mensagem_id, item])));
    } catch {
      // Sem a lista, o cartão aparece sem os números de confirmação.
    }
  }

  protected async carregarAnteriores(): Promise<void> {
    const primeira = this.mensagens()[0];
    if (!primeira) {
      return;
    }
    const anteriores = await firstValueFrom(
      this.api.get<Mensagem[]>(
        `/conversas/${this.conversaId()}/mensagens?limite=50&antes_de=${primeira.id}`,
      ),
    );
    this.temMais.set(anteriores.length >= 50);
    this.mensagens.update((atuais) => [...anteriores, ...atuais]);
  }

  protected minha(mensagem: Mensagem): boolean {
    return mensagem.autor?.id === this.sessao.usuario()?.id;
  }

  /** Mostra o nome do autor só na primeira mensagem seguida da mesma pessoa. */
  protected mostrarAutor(posicao: number): boolean {
    const lista = this.mensagens();
    const mensagem = lista[posicao];
    if (!mensagem || this.minha(mensagem) || this.conversa()?.tipo === 'individual') {
      return false;
    }
    return !this.continuacao(posicao);
  }

  /** Mensagens seguidas da mesma pessoa, no mesmo dia, encostam uma na outra. */
  protected continuacao(posicao: number): boolean {
    const lista = this.mensagens();
    const atual = lista[posicao];
    const anterior = lista[posicao - 1];
    if (!atual || !anterior) {
      return false;
    }
    if (
      ['sistema', 'alerta'].includes(atual.tipo) ||
      ['sistema', 'alerta'].includes(anterior.tipo)
    ) {
      return false;
    }
    if (anterior.autor?.id !== atual.autor?.id) {
      return false;
    }
    const diferenca = new Date(atual.criada_em).getTime() - new Date(anterior.criada_em).getTime();
    return diferenca < 6 * 60_000 && this.mesmoDia(anterior.criada_em, atual.criada_em);
  }

  protected abreDia(posicao: number): boolean {
    const lista = this.mensagens();
    const anterior = lista[posicao - 1];
    return !anterior || !this.mesmoDia(anterior.criada_em, lista[posicao].criada_em);
  }

  private mesmoDia(a: string, b: string): boolean {
    return new Date(a).toDateString() === new Date(b).toDateString();
  }

  protected rotuloDoDia(iso: string): string {
    return rotuloDoDia(iso);
  }

  protected hora(iso: string): string {
    return horaCurta(iso);
  }

  protected sigla(nome: string): string {
    return iniciais(nome);
  }

  protected cor(nome: string): number {
    return corDoAvatar(nome);
  }

  protected tamanho(mensagem: Mensagem): string {
    return tamanhoDeArquivo(mensagem.conteudo_json.tamanho);
  }

  protected classeDoIcone(mensagem: Mensagem): string {
    const extensao = (mensagem.conteudo_json.nome ?? '').split('.').pop()?.toLowerCase() ?? '';
    return EXTENSAO[extensao]?.[0] ?? 'file';
  }

  protected rotuloDoIcone(mensagem: Mensagem): string {
    const extensao = (mensagem.conteudo_json.nome ?? '').split('.').pop()?.toLowerCase() ?? '';
    return EXTENSAO[extensao]?.[1] ?? 'ARQ';
  }

  protected nomeDoRegistro(mensagem: Mensagem): string {
    const tipo = String((mensagem.conteudo_json as Record<string, unknown>)['tipo'] ?? '');
    return TIPO_DE_REGISTRO[tipo] ?? 'Registro';
  }

  protected urlDoAnexo(mensagem: Mensagem): string {
    return `${ambiente.urlDaApi}/anexos/${mensagem.conteudo_json.anexo_id}`;
  }

  protected todosLeram(mensagem: Mensagem): boolean {
    return (
      (mensagem.lidas ?? 0) >= (mensagem.destinatarios ?? 0) && (mensagem.destinatarios ?? 0) > 0
    );
  }

  protected recibo(mensagem: Mensagem): string {
    return `${mensagem.lidas ?? 0} de ${mensagem.destinatarios ?? 0} leram`;
  }

  protected confirmacoes(mensagem: Mensagem): number {
    return this.comunicados().get(mensagem.id)?.confirmacoes ?? 0;
  }

  protected totalDePessoas(mensagem: Mensagem): number {
    return this.comunicados().get(mensagem.id)?.total_de_pessoas ?? 0;
  }

  protected jaConfirmei(mensagem: Mensagem): boolean {
    return this.comunicados().get(mensagem.id)?.confirmado ?? false;
  }

  protected porcentagemLida(mensagem: Mensagem): number {
    const total = this.totalDePessoas(mensagem);
    return total ? Math.round((this.confirmacoes(mensagem) / total) * 100) : 0;
  }

  protected async confirmarLeitura(mensagem: Mensagem): Promise<void> {
    try {
      await firstValueFrom(this.api.post(`/comunicados/${mensagem.id}/confirmacao`));
      await this.carregarComunicados();
      await this.avisos.contar();
    } catch (erro) {
      this.erro.set(
        erro instanceof ErroDeApi ? erro.message : 'Não consegui registrar a confirmação.',
      );
    }
  }

  protected async verQuemFalta(mensagem: Mensagem): Promise<void> {
    try {
      this.leituras.set(
        await firstValueFrom(
          this.api.get<LeiturasDoComunicado>(`/comunicados/${mensagem.id}/leituras`),
        ),
      );
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui ver as confirmações.');
    }
  }

  protected async lembrar(): Promise<void> {
    const atual = this.leituras();
    if (!atual) {
      return;
    }
    try {
      await firstValueFrom(this.api.post(`/comunicados/${atual.mensagem_id}/lembrete`));
      this.leituras.set(null);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui enviar o lembrete.');
    }
  }

  protected async publicar(): Promise<void> {
    if (!this.comTitulo().trim() || !this.comTexto().trim() || this.enviando()) {
      return;
    }
    this.enviando.set(true);
    try {
      await firstValueFrom(
        this.api.post('/comunicados', {
          titulo: this.comTitulo().trim(),
          texto: this.comTexto().trim(),
          prazo: this.comPrazo() || null,
          pede_confirmacao: this.comPede(),
          urgente: this.comUrgente(),
        }),
      );
      this.novoComunicado.set(false);
      this.comTitulo.set('');
      this.comTexto.set('');
      this.comPrazo.set('');
      await this.recarregarMensagens();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui publicar.');
    } finally {
      this.enviando.set(false);
    }
  }

  protected avisarQueDigita(): void {
    clearTimeout(this.avisoDeDigitacao);
    this.avisoDeDigitacao = setTimeout(
      () => this.tempoReal.avisarQueEstaDigitando(this.conversaId()),
      250,
    );
  }

  protected enviarComEnter(evento: Event): void {
    const teclado = evento as KeyboardEvent;
    if (!teclado.shiftKey) {
      evento.preventDefault();
      void this.enviar();
    }
  }

  protected async escolherArquivo(evento: Event): Promise<void> {
    const entrada = evento.target as HTMLInputElement;
    const arquivo = entrada.files?.[0];
    entrada.value = '';
    if (!arquivo) {
      return;
    }
    try {
      this.anexoEscolhido.set(
        await firstValueFrom(this.api.enviarArquivo<AnexoCriado>('/anexos', arquivo)),
      );
      this.erro.set(null);
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui enviar o arquivo.');
    }
  }

  protected async alternarSilencio(): Promise<void> {
    const conversa = this.conversa();
    if (!conversa) {
      return;
    }
    const atualizada = await firstValueFrom(
      this.api.patch<ConversaDetalhe>(`/conversas/${conversa.id}`, {
        silenciada: !conversa.silenciada,
      }),
    );
    this.conversa.set(atualizada);
  }

  protected async enviar(): Promise<void> {
    if (!this.podeEnviar() || this.enviando()) {
      return;
    }
    this.enviando.set(true);
    const anexo = this.anexoEscolhido();

    const corpo = anexo
      ? { tipo: 'anexo', anexo_id: anexo.id, texto: this.texto().trim() || null }
      : { tipo: 'texto', texto: this.texto().trim() };

    try {
      await firstValueFrom(
        this.api.post<Mensagem>(`/conversas/${this.conversaId()}/mensagens`, corpo),
      );
      this.texto.set('');
      this.anexoEscolhido.set(null);
      this.erro.set(null);
      await this.recarregarMensagens();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui enviar.');
    } finally {
      this.enviando.set(false);
    }
  }
}
