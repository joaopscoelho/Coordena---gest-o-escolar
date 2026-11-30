import { Component, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Api } from '../nucleo/api';
import { Sessao } from '../nucleo/sessao';
import { Icone } from '../ui/icone';

interface EstadoDoDrive {
  conectado: boolean;
  conta: string | null;
}

@Component({
  selector: 'co-arquivos',
  imports: [Icone],
  template: `
    <section class="main">
      <div class="page">
        <div class="page-in">
          <div class="page-head">
            <div>
              <h1 class="view-title">Arquivos</h1>
              <p class="sub">
                <span class="scope"
                  ><co-i nome="folder" tam="sm" />Drive compartilhado da escola</span
                >
                @if (estado()?.conectado) {
                  <span>Conectado como {{ estado()?.conta }}</span>
                } @else {
                  <span>Google Drive não está conectado</span>
                }
              </p>
            </div>
          </div>

          @if (estado()?.conectado) {
            <div class="info-strip">
              <co-i nome="info" tam="sm" />
              <span>
                O Coordena mostra só o que o Drive já permite para você. Quem dá ou tira acesso
                continua sendo o Drive, e o app não guarda cópia dos arquivos.
              </span>
            </div>
          } @else {
            <section class="panel">
              <div class="panel-h">
                <div>
                  <h2>O Google Drive da escola não está conectado</h2>
                  <p>
                    Enquanto a conexão não é liberada, os arquivos continuam no Drive e as conversas
                    seguem funcionando normalmente.
                  </p>
                </div>
              </div>
              <div class="panel-b">
                <div class="warnbox">
                  <co-i nome="lock" tam="sm" />
                  <span>
                    Para ler as pastas da escola, o Coordena precisa da autorização do Google
                    Workspace da rede estadual. Quem libera é a SEE-MG, e a direção da escola
                    conclui a conexão depois disso em
                    <strong>Minha conta</strong>.
                  </span>
                </div>

                <p class="muted small">Com a conexão feita, esta tela passa a mostrar:</p>
                <ul class="rule-list">
                  <li>
                    <span class="st info"><co-i nome="folder" />Pastas da escola</span>
                    <span>Direção, Secretaria, Pedagógico, Turmas, Comunicados e Reuniões.</span>
                    <p>
                      Cada pessoa vê somente as pastas em que já está no compartilhamento do Drive.
                    </p>
                  </li>
                  <li>
                    <span class="st info"><co-i nome="send" />Arquivo numa conversa</span>
                    <span>Compartilha o link, e o arquivo continua no Drive.</span>
                    <p>
                      Antes de enviar, o app avisa quem daquela conversa ainda não tem acesso ao
                      arquivo.
                    </p>
                  </li>
                  <li>
                    <span class="st info"><co-i nome="unlock" />Pedido de acesso</span>
                    <span>Quem não tem acesso pede ali mesmo, e quem cuida da pasta libera.</span>
                    <p>
                      A permissão é alterada no próprio Drive, com a conta de quem compartilha. O
                      Coordena nunca guarda cópia dos arquivos.
                    </p>
                  </li>
                </ul>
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
export class Arquivos {
  private readonly api = inject(Api);
  protected readonly sessao = inject(Sessao);

  protected readonly estado = signal<EstadoDoDrive | null>({ conectado: false, conta: null });

  constructor() {
    void this.verificar();
  }

  /** Pergunta ao servidor se o Drive da escola já está conectado. */
  private async verificar(): Promise<void> {
    try {
      this.estado.set(await firstValueFrom(this.api.get<EstadoDoDrive>('/drive/estado')));
    } catch {
      // Sem a rota, o Drive ainda não está conectado nesta escola.
      this.estado.set({ conectado: false, conta: null });
    }
  }
}
