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
  tem_senha?: boolean;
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

// ------------------------------------------- conversas, comunicados e avisos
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

// ----------------------------- frequência, importação de planilha e busca ativa
export type TipoAlerta =
  'reprovacao_por_falta' | 'conselho_tutelar' | 'busca_ativa' | 'pe_de_meia' | 'media';

export type Severidade = 'atencao' | 'grave';
export type SituacaoBuscaAtiva = 'aberta' | 'em_contato' | 'encerrada';
export type ResultadoBuscaAtiva =
  'retornou' | 'transferido' | 'sem_contato' | 'conselho_tutelar' | 'outro';
export type TipoImportacao = 'completo' | 'busca_ativa';
export type Faixa =
  'abaixo_de_50' | 'entre_50_e_75' | 'entre_75_e_90' | 'acima_de_90' | 'sem_dados';

export interface RetratoDeFrequencia {
  dias_letivos: number | null;
  faltas: number | null;
  faltas_justificadas_importadas: number | null;
  dias_mes: number | null;
  faltas_mes: number | null;
  faltas_seguidas: number | null;
  media: number | null;
  percentual_presenca: number | null;
}

export interface AlertaResumo {
  tipo: TipoAlerta;
  severidade: Severidade;
  aberto_em: string;
}

export interface BuscaAtivaResumo {
  id: number;
  situacao: SituacaoBuscaAtiva;
  aberta_em: string;
  motivo: string | null;
  resultado: ResultadoBuscaAtiva | null;
  encerrada_em: string | null;
  aluno?: Aluno | null;
}

export interface AlunoNaFrequencia {
  aluno: Aluno;
  retrato: RetratoDeFrequencia | null;
  alertas: AlertaResumo[];
  busca_ativa: BuscaAtivaResumo | null;
  faixa: Faixa;
}

export interface SituacaoDaTurma {
  turma_id: number;
  nome: string;
  alunos: number;
  faixas: Record<string, number>;
}

export interface ResumoDaFrequencia {
  total_de_alunos: number;
  com_dados: number;
  frequencia_media: number | null;
  abaixo_de_75: number;
  conselho_tutelar: number;
  busca_ativa: number;
  pe_de_meia_em_risco: number;
  alerta_de_media: number;
  faltas_justificadas: number;
  turmas: SituacaoDaTurma[];
  ultima_importacao: {
    id: number;
    arquivo: string;
    tipo: string;
    aplicada_em: string | null;
    por: string | null;
  } | null;
}

export interface AlertaDoAluno {
  tipo: string;
  severidade: string;
  explicacao: string;
  detalhe: string | null;
  aberto_em: string;
}

export interface RegistroDoAluno {
  id: number;
  tipo: string;
  texto: string;
  criado_em: string;
  autor: PessoaResumo | null;
}

export interface FichaDoAluno {
  aluno: Aluno;
  turma: TurmaResumo | null;
  retrato: RetratoDeFrequencia | null;
  alertas: AlertaDoAluno[];
  evolucao: {
    importacao_id: number;
    percentual: number | null;
    faltas: number | null;
    dias_letivos: number | null;
  }[];
  historico: RegistroDoAluno[];
  busca_ativa: BuscaAtivaResumo | null;
  limite_conselho_tutelar: number | null;
}

export interface ColunaDaPlanilha {
  chave: string;
  rotulo: string;
  obrigatorio_no_completo: boolean;
  obrigatorio_na_busca_ativa: boolean;
}

export interface ErroDeLinha {
  numero: number;
  aba: string;
  coluna: string | null;
  mensagem: string;
}

export interface PreviaDaImportacao {
  importacao_id: number;
  tipo: TipoImportacao;
  arquivo_nome: string;
  abas: string[];
  cabecalho: string[];
  mapa: Record<string, string>;
  campos: ColunaDaPlanilha[];
  linhas_validas: number;
  erros: ErroDeLinha[];
  alunos_novos: string[];
  alunos_conhecidos: number;
  turmas_novas: string[];
  alertas_que_surgem: { aluno: string; tipo: string }[];
  alertas_que_somem: { aluno: string; tipo: string }[];
  faixas: Record<string, number>;
  dias_letivos_estimados: number | null;
  aviso_de_dias_letivos: string | null;
  exemplo: Record<string, unknown>[];
}

export interface ImportacaoNaLista {
  id: number;
  tipo: TipoImportacao;
  situacao: 'previa' | 'aplicada' | 'desfeita';
  arquivo_nome: string;
  linhas: number;
  linhas_com_erro: number;
  criado_em: string;
  aplicada_em: string | null;
  desfeita_em: string | null;
  resumo_json: Record<string, unknown> | null;
  criado_por: PessoaResumo | null;
}

export interface LinhaDoConselhoTutelar {
  matricula: string;
  nome: string;
  turma: string;
  dias_letivos: number | null;
  faltas: number | null;
  faltas_justificadas: number | null;
  percentual_presenca: number | null;
  limite: number | null;
}

export interface RelacaoDoConselhoTutelar {
  geradaem: string;
  escola: string;
  total: number;
  linhas: LinhaDoConselhoTutelar[];
  texto: string;
}

export const NOME_DO_ALERTA: Record<TipoAlerta, string> = {
  reprovacao_por_falta: 'Risco de reprovação por falta',
  conselho_tutelar: 'Caso para o Conselho Tutelar',
  busca_ativa: 'Busca ativa',
  pe_de_meia: 'Pé-de-Meia bloqueado',
  media: 'Média baixa',
};

export const NOME_CURTO_DO_ALERTA: Record<TipoAlerta, string> = {
  reprovacao_por_falta: 'Reprovação',
  conselho_tutelar: 'Conselho',
  busca_ativa: 'Busca ativa',
  pe_de_meia: 'Pé-de-Meia',
  media: 'Média',
};

export const NOME_DA_FAIXA: Record<string, string> = {
  abaixo_de_50: 'Abaixo de 50%',
  entre_50_e_75: 'De 50% a 75%',
  entre_75_e_90: 'De 75% a 90%',
  acima_de_90: 'Acima de 90%',
  sem_dados: 'Sem dados',
};

export const NOME_DO_RESULTADO: Record<ResultadoBuscaAtiva, string> = {
  retornou: 'Voltou às aulas',
  transferido: 'Transferido',
  sem_contato: 'Sem contato com a família',
  conselho_tutelar: 'Encaminhado ao Conselho Tutelar',
  outro: 'Outro',
};

// -------------------------- calendário letivo e faltas justificadas por lei
export type TipoDeDia = 'feriado' | 'recesso' | 'sem_aula' | 'ponto_facultativo' | 'sabado_letivo';

export type TipoDeEvento =
  'reuniao' | 'prazo' | 'avaliacao' | 'conselho_de_classe' | 'evento_da_escola' | 'outro';

export type PublicoDoEvento = 'equipe' | 'professores' | 'direcao' | 'escola';

export type MotivoLegal =
  | 'exercicios_domiciliares'
  | 'gestante'
  | 'guarda_religiosa'
  | 'servico_militar'
  | 'atestado'
  | 'obito_na_familia'
  | 'outro';

export interface PeriodoNoResumo {
  id: number;
  nome: string;
  inicio: string;
  fim: string;
  dias_letivos: number;
}

export interface DiaNoResumo {
  id: number;
  inicio: string;
  fim: string;
  nome: string;
  tipo: string;
  conta_como_letivo: boolean;
}

export interface ResumoDoCalendario {
  ano: number;
  inicio: string;
  fim: string;
  dias_letivos: number;
  ate_hoje: number;
  restantes: number;
  fecha_o_minimo: boolean;
  faltam_para_o_minimo: number;
  periodos: PeriodoNoResumo[];
  dias: DiaNoResumo[];
}

export interface EventoResumo {
  id: number;
  titulo: string;
  tipo: TipoDeEvento;
  inicio: string;
  fim: string;
  hora: string | null;
  descricao: string | null;
  publico: PublicoDoEvento;
}

export interface AvisoDaJustificativa {
  texto: string;
  grave: boolean;
}

export interface JustificativaNaFicha {
  id: number;
  inicio: string;
  fim: string;
  dias_letivos: number;
  sai_da_conta: boolean;
  criado_em: string;
  criado_por: string | null;
  exige_atividades: boolean;
  motivo: string | null;
  motivo_em_palavras: string | null;
  base_legal: string | null;
  detalhe: string | null;
  observacao: string | null;
  documento_anexo_id: number | null;
}

export const NOME_DO_TIPO_DE_DIA: Record<TipoDeDia, string> = {
  feriado: 'Feriado',
  recesso: 'Recesso',
  sem_aula: 'Dia sem aula',
  ponto_facultativo: 'Ponto facultativo',
  sabado_letivo: 'Sábado letivo',
};

export const NOME_DO_TIPO_DE_EVENTO: Record<TipoDeEvento, string> = {
  reuniao: 'Reunião',
  prazo: 'Prazo',
  avaliacao: 'Avaliação',
  conselho_de_classe: 'Conselho de classe',
  evento_da_escola: 'Evento da escola',
  outro: 'Outro',
};

export const NOME_DO_MOTIVO: Record<MotivoLegal, string> = {
  exercicios_domiciliares: 'Exercícios domiciliares',
  gestante: 'Gestante',
  guarda_religiosa: 'Guarda religiosa',
  servico_militar: 'Serviço militar',
  atestado: 'Atestado médico',
  obito_na_familia: 'Óbito na família',
  outro: 'Outro',
};

/** RN07 — os motivos que tiram a falta da conta de frequência. */
export const MOTIVOS_QUE_SAEM_DA_CONTA: MotivoLegal[] = [
  'exercicios_domiciliares',
  'gestante',
  'guarda_religiosa',
  'servico_militar',
];
