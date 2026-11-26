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
import { horaCurta, tamanhoDeArquivo, tiqueDeRecibo } from '../nucleo/formato';
import { AnexoCriado, Aluno, ConversaDetalhe, Mensagem } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';
import { TempoReal } from '../nucleo/tempo-real';

@Component({
  selector: 'co-conversa',
  imports: [FormsModule, RouterLink],
  template: `
    <header class="topo">
      <a routerLink="/conversas" class="voltar" aria-label="Voltar para as conversas">‹</a>
      <div class="titulo">
        <h1>{{ conversa()?.titulo ?? 'Conversa' }}</h1>
        <p class="detalhe">
          @if (digitando()) {
            {{ digitando() }} está digitando…
          } @else if (conversa()?.tipo === 'turma') {
            {{ conversa()?.membros?.length }} na equipe desta turma
          } @else if (conversa()?.tipo === 'canal') {
            Só a direção publica aqui
          } @else if (conversa()?.tipo === 'grupo') {
            {{ conversa()?.membros?.length }} participantes
          }
        </p>
      </div>
      <button
        type="button"
        class="discreto"
        (click)="alternarSilencio()"
        [attr.aria-label]="conversa()?.silenciada ? 'Reativar avisos' : 'Silenciar conversa'"
      >
        {{ conversa()?.silenciada ? '◌' : '◉' }}
      </button>
    </header>

    @if (erro()) {
      <p class="aviso erro" role="alert">{{ erro() }}</p>
    }

    <div class="mensagens" #painel>
      @if (temMais()) {
        <button type="button" class="secundario carregar-mais" (click)="carregarAnteriores()">
          Ver mensagens anteriores
        </button>
      }

      @for (mensagem of mensagens(); track mensagem.id) {
        <article
          class="mensagem"
          [class.minha]="minha(mensagem)"
          [class.do-sistema]="mensagem.tipo === 'sistema'"
          [class.comunicado]="mensagem.tipo === 'comunicado'"
        >
          @if (!minha(mensagem) && mensagem.autor && mostrarAutor(mensagem)) {
            <p class="autor">{{ mensagem.autor.nome }}</p>
          }

          @if (mensagem.comunicado) {
            <p class="titulo-do-comunicado">
              {{ mensagem.comunicado.titulo }}
              @if (mensagem.comunicado.urgente) {
                <span class="etiqueta alerta">urgente</span>
              }
            </p>
          }

          @if (mensagem.tipo === 'registro') {
            <p class="sobre-aluno">Registro sobre {{ mensagem.conteudo_json.aluno_nome }}</p>
          }

          @if (mensagem.tipo === 'anexo') {
            <a class="anexo" [href]="urlDoAnexo(mensagem)" target="_blank" rel="noopener">
              <span aria-hidden="true">📎</span>
              <span class="nome">{{ mensagem.conteudo_json.nome }}</span>
              <span class="tamanho">{{ tamanho(mensagem) }}</span>
            </a>
          }

          @if (mensagem.conteudo_json.texto) {
            <p class="texto">{{ mensagem.conteudo_json.texto }}</p>
          }

          <p class="rodape">
            <span>{{ hora(mensagem.criada_em) }}</span>
            @if (minha(mensagem) && mensagem.destinatarios) {
              <span class="recibo" [title]="recibo(mensagem)">{{ tique(mensagem) }}</span>
            }
          </p>
        </article>
      } @empty {
        <p class="vazio">Nenhuma mensagem por aqui ainda.</p>
      }
    </div>

    @if (podePublicar()) {
      <form class="caixa-de-envio" (ngSubmit)="enviar()">
        @if (anexoEscolhido()) {
          <p class="anexo-escolhido">
            📎 {{ anexoEscolhido()!.nome }}
            <button type="button" class="discreto" (click)="anexoEscolhido.set(null)">
              remover
            </button>
          </p>
        }
        @if (registroSobre()) {
          <p class="anexo-escolhido">
            Registro sobre {{ registroSobre()!.nome }}
            <button type="button" class="discreto" (click)="registroSobre.set(null)">
              remover
            </button>
          </p>
        }

        <div class="linha">
          <label class="clipe" [attr.aria-label]="'Anexar arquivo'">
            <input
              type="file"
              (change)="escolherArquivo($event)"
              accept="image/*,application/pdf,.csv,.xlsx,.docx"
            />
            <span aria-hidden="true">＋</span>
          </label>

          <textarea
            name="texto"
            rows="1"
            [(ngModel)]="texto"
            (ngModelChange)="avisarQueDigita()"
            (keydown.control.enter)="enviar()"
            placeholder="Escreva uma mensagem"
            aria-label="Mensagem"
          ></textarea>

          <button type="submit" [disabled]="!podeEnviar() || enviando()" aria-label="Enviar">
            ➤
          </button>
        </div>

        @if (conversa()?.tipo === 'turma' && alunos().length > 0) {
          <details class="registro">
            <summary>Registrar algo sobre um aluno</summary>
            <ul>
              @for (aluno of alunos(); track aluno.id) {
                <li>
                  <button type="button" class="discreto" (click)="escolherAluno(aluno)">
                    {{ aluno.nome }}
                  </button>
                </li>
              }
            </ul>
          </details>
        }
      </form>
    } @else {
      <p class="so-leitura">Só a direção publica neste canal.</p>
    }
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      min-height: calc(100dvh - var(--altura-barra) - 5rem);
    }

    .topo {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      margin-bottom: 0.75rem;
    }

    .voltar {
      font-size: 1.6rem;
      line-height: 1;
      text-decoration: none;
      color: var(--texto);
      padding: 0 0.3rem;
    }

    .titulo {
      flex: 1;
      min-width: 0;
    }

    .titulo h1 {
      font-size: 1.15rem;
      margin: 0;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .detalhe {
      margin: 0;
      font-size: 0.78rem;
      color: var(--texto-suave);
    }

    .mensagens {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      padding-bottom: 1rem;
      overflow-y: auto;
    }

    .carregar-mais {
      align-self: center;
      font-size: 0.8rem;
      min-height: 36px;
    }

    .mensagem {
      max-width: min(82%, 540px);
      padding: 0.55rem 0.75rem;
      border-radius: 14px;
      background: var(--fundo-cartao);
      border: 1px solid var(--borda);
      align-self: flex-start;
    }

    .mensagem.minha {
      align-self: flex-end;
      background: var(--primaria);
      color: var(--primaria-contraste);
      border-color: transparent;
    }

    .mensagem.minha .rodape,
    .mensagem.minha .autor {
      color: color-mix(in srgb, var(--primaria-contraste) 75%, transparent);
    }

    .mensagem.do-sistema {
      align-self: center;
      background: transparent;
      border: 0;
      color: var(--texto-suave);
      font-size: 0.82rem;
      text-align: center;
    }

    .mensagem.comunicado {
      border-left: 4px solid var(--primaria);
      max-width: 100%;
      width: 100%;
    }

    .autor {
      margin: 0 0 0.2rem;
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--texto-suave);
    }

    .titulo-do-comunicado {
      margin: 0 0 0.3rem;
      font-weight: 700;
      display: flex;
      gap: 0.4rem;
      align-items: center;
      flex-wrap: wrap;
    }

    .sobre-aluno {
      margin: 0 0 0.2rem;
      font-size: 0.78rem;
      font-weight: 700;
      opacity: 0.85;
    }

    .texto {
      margin: 0;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }

    .anexo {
      display: flex;
      align-items: center;
      gap: 0.4rem;
      padding: 0.4rem 0.5rem;
      margin-bottom: 0.3rem;
      border-radius: 10px;
      background: var(--fundo-suave);
      color: var(--texto);
      text-decoration: none;
      font-size: 0.85rem;
    }

    .anexo .nome {
      font-weight: 600;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .anexo .tamanho {
      color: var(--texto-suave);
      margin-left: auto;
      font-size: 0.75rem;
    }

    .rodape {
      display: flex;
      gap: 0.4rem;
      justify-content: flex-end;
      align-items: center;
      margin: 0.2rem 0 0;
      font-size: 0.7rem;
      color: var(--texto-suave);
    }

    .caixa-de-envio {
      position: sticky;
      bottom: 0;
      background: var(--fundo);
      padding-top: 0.5rem;
    }

    .linha {
      display: flex;
      align-items: flex-end;
      gap: 0.4rem;
    }

    textarea {
      resize: none;
      min-height: 44px;
      max-height: 140px;
      field-sizing: content;
      border-radius: 22px;
    }

    .clipe {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      flex: none;
      margin: 0;
      border-radius: 50%;
      background: var(--fundo-suave);
      cursor: pointer;
      font-size: 1.2rem;
    }

    .clipe input {
      display: none;
    }

    .linha button[type='submit'] {
      width: 44px;
      height: 44px;
      flex: none;
      padding: 0;
      border-radius: 50%;
    }

    .anexo-escolhido {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      margin: 0 0 0.4rem;
      font-size: 0.85rem;
      color: var(--texto-suave);
    }

    .registro {
      margin-top: 0.5rem;
      font-size: 0.85rem;
      color: var(--texto-suave);
    }

    .registro ul {
      list-style: none;
      margin: 0.3rem 0 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.3rem;
    }

    .so-leitura {
      text-align: center;
      color: var(--texto-suave);
      font-size: 0.85rem;
      padding: 0.75rem;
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

  protected readonly texto = signal('');
  protected readonly anexoEscolhido = signal<AnexoCriado | null>(null);
  protected readonly registroSobre = signal<Aluno | null>(null);

  private descerDepoisDeRenderizar = false;
  private avisoDeDigitacao?: ReturnType<typeof setTimeout>;
  private limpezaDoDigitando?: ReturnType<typeof setTimeout>;

  protected readonly conversaId = computed(() => Number(this.id()));

  protected readonly podePublicar = computed(() => {
    const conversa = this.conversa();
    if (!conversa) {
      return false;
    }
    return !conversa.so_direcao_publica || this.sessao.usuario()?.perfil === 'direcao';
  });

  protected readonly podeEnviar = computed(() => !!this.texto().trim() || !!this.anexoEscolhido());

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

  protected mostrarAutor(mensagem: Mensagem): boolean {
    const lista = this.mensagens();
    const posicao = lista.indexOf(mensagem);
    const anterior = lista[posicao - 1];
    return !anterior || anterior.autor?.id !== mensagem.autor?.id;
  }

  protected hora(iso: string): string {
    return horaCurta(iso);
  }

  protected tamanho(mensagem: Mensagem): string {
    return tamanhoDeArquivo(mensagem.conteudo_json.tamanho);
  }

  protected urlDoAnexo(mensagem: Mensagem): string {
    return `${ambiente.urlDaApi}/anexos/${mensagem.conteudo_json.anexo_id}`;
  }

  protected tique(mensagem: Mensagem): string {
    return tiqueDeRecibo(mensagem.lidas, mensagem.destinatarios);
  }

  protected recibo(mensagem: Mensagem): string {
    return `${mensagem.lidas ?? 0} de ${mensagem.destinatarios} leram`;
  }

  protected avisarQueDigita(): void {
    clearTimeout(this.avisoDeDigitacao);
    this.avisoDeDigitacao = setTimeout(
      () => this.tempoReal.avisarQueEstaDigitando(this.conversaId()),
      250,
    );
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

  protected escolherAluno(aluno: Aluno): void {
    this.registroSobre.set(aluno);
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
    const registro = this.registroSobre();

    const corpo = registro
      ? { tipo: 'registro', aluno_id: registro.id, texto: this.texto().trim() }
      : anexo
        ? { tipo: 'anexo', anexo_id: anexo.id, texto: this.texto().trim() || null }
        : { tipo: 'texto', texto: this.texto().trim() };

    try {
      await firstValueFrom(
        this.api.post<Mensagem>(`/conversas/${this.conversaId()}/mensagens`, corpo),
      );
      this.texto.set('');
      this.anexoEscolhido.set(null);
      this.registroSobre.set(null);
      this.erro.set(null);
      await this.recarregarMensagens();
    } catch (erro) {
      this.erro.set(erro instanceof ErroDeApi ? erro.message : 'Não consegui enviar.');
    } finally {
      this.enviando.set(false);
    }
  }
}
