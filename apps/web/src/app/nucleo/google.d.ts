/** Tipos mínimos da biblioteca Google Identity Services carregada por script. */
declare namespace google.accounts.id {
  interface RespostaDeCredencial {
    credential: string;
    select_by?: string;
  }

  interface Configuracao {
    client_id: string;
    callback: (resposta: RespostaDeCredencial) => void;
    auto_select?: boolean;
    cancel_on_tap_outside?: boolean;
    use_fedcm_for_prompt?: boolean;
    hd?: string;
  }

  interface ConfiguracaoDoBotao {
    type?: 'standard' | 'icon';
    theme?: 'outline' | 'filled_blue' | 'filled_black';
    size?: 'small' | 'medium' | 'large';
    text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
    shape?: 'rectangular' | 'pill' | 'circle' | 'square';
    logo_alignment?: 'left' | 'center';
    width?: number;
    locale?: string;
  }

  function initialize(configuracao: Configuracao): void;
  function renderButton(elemento: HTMLElement, configuracao: ConfiguracaoDoBotao): void;
  function disableAutoSelect(): void;
}
