import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, ErroDeApi } from './api';
import { Google } from './google';
import { UsuarioAtual } from './modelos';

/** Estado de quem está usando o app (RF01 a RF03). */
@Injectable({ providedIn: 'root' })
export class Sessao {
  private readonly api = inject(Api);
  private readonly google = inject(Google);
  private readonly router = inject(Router);

  private readonly _usuario = signal<UsuarioAtual | null>(null);
  private readonly _carregando = signal(true);
  private readonly _erro = signal<string | null>(null);

  readonly usuario = this._usuario.asReadonly();
  readonly carregando = this._carregando.asReadonly();
  readonly erro = this._erro.asReadonly();

  readonly autenticado = computed(() => this._usuario() !== null);
  readonly pendente = computed(() => this._usuario()?.perfil === 'pendente');
  readonly primeiroNome = computed(() => this._usuario()?.nome.split(' ')[0] ?? '');

  pode(capacidade: string): boolean {
    return this._usuario()?.capacidades.includes(capacidade) ?? false;
  }

  /** Busca a sessão aberta; usado uma vez ao abrir o app e pelos guardas. */
  async carregar(): Promise<UsuarioAtual | null> {
    this._carregando.set(true);
    try {
      const usuario = await firstValueFrom(this.api.get<UsuarioAtual>('/me'));
      this._usuario.set(usuario);
      return usuario;
    } catch {
      this._usuario.set(null);
      return null;
    } finally {
      this._carregando.set(false);
    }
  }

  async entrarComGoogle(credencial: string): Promise<void> {
    this._erro.set(null);
    this._carregando.set(true);
    try {
      const usuario = await firstValueFrom(
        this.api.post<UsuarioAtual>('/auth/google', { credencial }),
      );
      this._usuario.set(usuario);
      await this.router.navigateByUrl(usuario.perfil === 'pendente' ? '/pendente' : '/');
    } catch (erro) {
      this._usuario.set(null);
      this._erro.set(
        erro instanceof ErroDeApi ? erro.message : 'Não consegui entrar. Tente de novo.',
      );
    } finally {
      this._carregando.set(false);
    }
  }

  /** Entrada sem Google, só quando o servidor está em modo de demonstração. */
  async entrarParaDemonstracao(email: string): Promise<void> {
    this._erro.set(null);
    this._carregando.set(true);
    try {
      const usuario = await firstValueFrom(
        this.api.post<UsuarioAtual>('/auth/demonstracao', { email }),
      );
      this._usuario.set(usuario);
      await this.router.navigateByUrl(usuario.perfil === 'pendente' ? '/pendente' : '/');
    } catch (erro) {
      this._erro.set(
        erro instanceof ErroDeApi ? erro.message : 'Não consegui entrar na demonstração.',
      );
    } finally {
      this._carregando.set(false);
    }
  }

  async sair(todosOsDispositivos = false): Promise<void> {
    try {
      await firstValueFrom(this.api.post(todosOsDispositivos ? '/auth/sair-todos' : '/auth/sair'));
    } finally {
      this.google.esquecerConta();
      this._usuario.set(null);
      await this.router.navigateByUrl('/entrar');
    }
  }
}
