/** Tipos que espelham os esquemas da API (apps/api/app/esquemas). */

export type Perfil = 'direcao' | 'especialista' | 'secretaria' | 'professor' | 'pendente';

export interface EscolaResumo {
  id: number;
  nome: string;
  codigo_inep: string | null;
}

export interface TurmaResumo {
  id: number;
  codigo_externo: string;
  nome_exibicao: string;
  serie: string;
  etapa: string;
  ano_letivo: number;
}

export interface Turma extends TurmaResumo {
  numero: number | null;
  ativa: boolean;
  total_de_alunos: number | null;
}

export interface Atribuicao {
  turma: TurmaResumo;
  disciplina: string;
}

export interface UsuarioResumo {
  id: number;
  email: string;
  nome: string;
  perfil: Perfil;
  ativo: boolean;
  foto_url: string | null;
  criado_em: string;
  ultimo_acesso_em: string | null;
  atribuicoes: Atribuicao[];
}

export interface UsuarioAtual extends UsuarioResumo {
  escola: EscolaResumo;
  capacidades: string[];
  sessao_expira_em: string | null;
}

export interface Aluno {
  id: number;
  matricula: string;
  nome: string;
  turma: TurmaResumo | null;
  participa_pe_de_meia: boolean;
  ativo: boolean;
}

export interface ErroDaApi {
  codigo: string;
  mensagem?: string;
  [chave: string]: unknown;
}

export const NOME_DO_PERFIL: Record<Perfil, string> = {
  direcao: 'Direção',
  especialista: 'Especialista em Educação Básica',
  secretaria: 'Secretaria',
  professor: 'Professor',
  pendente: 'Aguardando liberação',
};

// --------------------------------------------------------------- fase 1
export type TipoConversa = 'canal' | 'grupo' | 'turma' | 'individual';

export type TipoMensagem =
  'texto' | 'anexo' | 'arquivo_drive' | 'registro' | 'alerta' | 'sistema' | 'comunicado';

export type TipoAviso =
  'comunicado' | 'mensagem' | 'mencao' | 'alerta_turma' | 'pedido_acesso' | 'evento' | 'sistema';

export interface PessoaResumo {
  id: number;
  nome: string;
  email: string;
  foto_url: string | null;
}

export interface Conversa {
  id: number;
  tipo: TipoConversa;
  titulo: string;
  turma: TurmaResumo | null;
  nao_lidas: number;
  fixada: boolean;
  silenciada: boolean;
  so_direcao_publica: boolean;
  ultima_mensagem_em: string | null;
  resumo_da_ultima: string | null;
}

export interface ConversaDetalhe extends Conversa {
  membros: PessoaResumo[];
}

export interface ConteudoDaMensagem {
  texto?: string;
  anexo_id?: number;
  nome?: string;
  tamanho?: number;
  tipo_mime?: string;
  aluno_id?: number;
  aluno_nome?: string;
}

export interface Mensagem {
  id: number;
  conversa_id: number;
  tipo: TipoMensagem;
  conteudo_json: ConteudoDaMensagem;
  criada_em: string;
  editada_em: string | null;
  autor: PessoaResumo | null;
  comunicado: {
    titulo: string;
    prazo: string | null;
    pede_confirmacao: boolean;
    urgente: boolean;
  } | null;
  entregues: number | null;
  lidas: number | null;
  destinatarios: number | null;
}

export interface AnexoCriado {
  id: number;
  nome: string;
  tamanho: number;
  tipo_mime: string;
}

export interface Comunicado {
  mensagem_id: number;
  titulo: string;
  texto: string;
  prazo: string | null;
  pede_confirmacao: boolean;
  urgente: boolean;
  publicado_em: string;
  autor: PessoaResumo | null;
  confirmado: boolean;
  confirmacoes: number;
  total_de_pessoas: number;
}

export interface LeituraDeComunicado {
  usuario_id: number;
  nome: string;
  confirmado_em: string | null;
  lembrado_em: string | null;
}

export interface LeiturasDoComunicado {
  mensagem_id: number;
  titulo: string;
  pede_confirmacao: boolean;
  prazo: string | null;
  confirmaram: LeituraDeComunicado[];
  faltam: LeituraDeComunicado[];
}

export interface Aviso {
  id: number;
  tipo: TipoAviso;
  titulo: string;
  texto: string | null;
  link_json: { conversa_id?: number; mensagem_id?: number; comunicado?: boolean } | null;
  lido_em: string | null;
  criado_em: string;
}

export interface PreferenciaDeNotificacao {
  silencio_noturno: boolean;
  hora_inicio_silencio: number;
  hora_fim_silencio: number;
  silencio_fim_de_semana: boolean;
  resumo_diario: boolean;
}

export const NOME_DO_TIPO_DE_CONVERSA: Record<TipoConversa, string> = {
  canal: 'Comunicados',
  grupo: 'Grupo',
  turma: 'Turma',
  individual: 'Conversa',
};
