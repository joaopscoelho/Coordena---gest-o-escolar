/** Configuração de desenvolvimento. A versão de produção está em ambiente.producao.ts. */
export const ambiente = {
  producao: false,
  /** Endereço da API (FastAPI). */
  urlDaApi: 'http://localhost:8000',
  /**
   * Client ID do OAuth do Google.
   * Crie em: Google Cloud Console > APIs e serviços > Credenciais > ID do cliente OAuth
   * (tipo "Aplicativo da Web"), com http://localhost:4200 nas origens autorizadas.
   */
  googleClientId: 'COLOQUE-AQUI.apps.googleusercontent.com',
};
