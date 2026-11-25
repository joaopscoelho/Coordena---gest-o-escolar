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
