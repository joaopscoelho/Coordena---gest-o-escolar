import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, throwError } from 'rxjs';
import { catchError } from 'rxjs/operators';

import { ambiente } from '../../ambiente/ambiente';
import { ErroDaApi } from './modelos';

export class ErroDeApi extends Error {
  constructor(
    readonly status: number,
    readonly codigo: string,
    mensagem: string,
  ) {
    super(mensagem);
  }
}

const MENSAGENS_PADRAO: Record<number, string> = {
  0: 'Não consegui falar com o servidor. Verifique a sua conexão.',
  403: 'Você não tem acesso a esta parte do sistema.',
  413: 'O arquivo é grande demais.',
  415: 'Esse tipo de arquivo não é aceito.',
  404: 'Não encontrei o que você pediu.',
  409: 'Isso já existe aqui.',
  429: 'Muitas tentativas. Espere um instante.',
  500: 'Algo deu errado no servidor.',
};

@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);

  get<T>(caminho: string): Observable<T> {
    return this.http.get<T>(this.url(caminho)).pipe(catchError(traduzirErro));
  }

  post<T>(caminho: string, corpo: unknown = {}): Observable<T> {
    return this.http.post<T>(this.url(caminho), corpo).pipe(catchError(traduzirErro));
  }

  patch<T>(caminho: string, corpo: unknown): Observable<T> {
    return this.http.patch<T>(this.url(caminho), corpo).pipe(catchError(traduzirErro));
  }

  put<T>(caminho: string, corpo: unknown): Observable<T> {
    return this.http.put<T>(this.url(caminho), corpo).pipe(catchError(traduzirErro));
  }

  delete<T>(caminho: string): Observable<T> {
    return this.http.delete<T>(this.url(caminho)).pipe(catchError(traduzirErro));
  }

  /** Envio de formulário com arquivo e campos (importação de planilha). */
  postFormData<T>(caminho: string, corpo: FormData): Observable<T> {
    return this.http.post<T>(this.url(caminho), corpo).pipe(catchError(traduzirErro));
  }

  /** Envio de arquivo (RF06): o navegador monta o multipart. */
  enviarArquivo<T>(caminho: string, arquivo: File): Observable<T> {
    const corpo = new FormData();
    corpo.append('arquivo', arquivo, arquivo.name);
    return this.http.post<T>(this.url(caminho), corpo).pipe(catchError(traduzirErro));
  }

  private url(caminho: string): string {
    return `${ambiente.urlDaApi}${caminho}`;
  }
}

function traduzirErro(resposta: HttpErrorResponse): Observable<never> {
  const detalhe = resposta.error?.detail as ErroDaApi | string | undefined;
  if (detalhe && typeof detalhe === 'object') {
    return throwError(
      () =>
        new ErroDeApi(
          resposta.status,
          detalhe.codigo,
          detalhe.mensagem ?? MENSAGENS_PADRAO[resposta.status] ?? 'Não deu certo.',
        ),
    );
  }
  return throwError(
    () =>
      new ErroDeApi(
        resposta.status,
        'erro_desconhecido',
        MENSAGENS_PADRAO[resposta.status] ?? 'Não deu certo.',
      ),
  );
}
