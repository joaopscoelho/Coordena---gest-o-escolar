import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { NOME_DO_PERFIL } from '../nucleo/modelos';
import { Sessao } from '../nucleo/sessao';

interface Modulo {
  titulo: string;
  descricao: string;
  fase: string;
  pronto: boolean;
  caminho?: string;
}

@Component({
  selector: 'co-inicio',
  imports: [RouterLink],
  template: `
    <h1>Olá, {{ sessao.primeiroNome() }}</h1>
    <p class="papel">
      <span class="etiqueta sucesso">{{ nomeDoPerfil() }}</span>
      @if (sessao.usuario()?.atribuicoes.length) {
        <span class="etiqueta">{{ sessao.usuario()!.atribuicoes.length }} turma(s)</span>
      }
    </p>

    <section class="cartao destaque">
      <h2>Fase 1 no ar</h2>
      <p>
        Já funcionam as conversas da equipe em tempo real, os grupos por turma, os comunicados com
        confirmação de leitura e os avisos. A frequência entra na próxima fase.
      </p>
    </section>

    <h2 class="titulo-da-secao">Módulos</h2>
    <ul class="lista">
      @for (modulo of modulos; track modulo.titulo) {
        <li class="cartao modulo" [class.aguardando]="!modulo.pronto">
          <div class="texto">
            <h3>{{ modulo.titulo }}</h3>
            <p>{{ modulo.descricao }}</p>
          </div>
          @if (modulo.pronto && modulo.caminho) {
            <a class="botao" [routerLink]="modulo.caminho">Abrir</a>
          } @else {
            <span class="etiqueta">{{ modulo.fase }}</span>
          }
        </li>
      }
    </ul>
  `,
  styles: `
    .papel {
      display: flex;
      gap: 0.4rem;
      flex-wrap: wrap;
      margin-bottom: 1.25rem;
    }

    .destaque {
      border-left: 4px solid var(--primaria);
    }

    .titulo-da-secao {
      margin: 1.5rem 0 0.75rem;
    }

    .modulo {
      display: flex;
      align-items: center;
      gap: 1rem;
    }

    .modulo .texto {
      flex: 1;
      min-width: 0;
    }

    .modulo h3 {
      margin-bottom: 0.15rem;
    }

    .modulo p {
      margin: 0;
      font-size: 0.88rem;
      color: var(--texto-suave);
    }

    .modulo.aguardando {
      opacity: 0.75;
    }
  `,
})
export class Inicio {
  protected readonly sessao = inject(Sessao);

  protected readonly nomeDoPerfil = computed(() => {
    const perfil = this.sessao.usuario()?.perfil;
    return perfil ? NOME_DO_PERFIL[perfil] : '';
  });

  protected readonly modulos: Modulo[] = [
    {
      titulo: 'Equipe',
      descricao: 'Aprovação de quem entra, perfis e atribuição de turmas.',
      fase: 'Fase 0',
      pronto: true,
      caminho: '/equipe',
    },
    {
      titulo: 'Turmas e alunos',
      descricao: 'Cadastro das turmas pelo código da SEE-MG e dos alunos de cada turma.',
      fase: 'Fase 0',
      pronto: true,
      caminho: '/turmas',
    },
    {
      titulo: 'Conversas',
      descricao: 'Mensagens da equipe, grupo por turma e registros sobre alunos.',
      fase: 'Fase 1',
      pronto: true,
      caminho: '/conversas',
    },
    {
      titulo: 'Comunicados',
      descricao: 'Comunicado oficial da direção, com prazo e confirmação de leitura.',
      fase: 'Fase 1',
      pronto: true,
      caminho: '/comunicados',
    },
    {
      titulo: 'Frequência',
      descricao: 'Importação das planilhas, gráficos, alertas, ficha do aluno e busca ativa.',
      fase: 'Fase 2',
      pronto: true,
      caminho: '/frequencia',
    },
    {
      titulo: 'Calendário letivo',
      descricao: 'Trimestres, feriados, sábados letivos, eventos e a contagem dos 200 dias.',
      fase: 'Fase 3',
      pronto: true,
      caminho: '/calendario',
    },
    {
      titulo: 'Arquivos do Drive',
      descricao: 'Pastas da escola com as permissões que cada pessoa já tem.',
      fase: 'Fase 4',
      pronto: false,
    },
  ];
}
