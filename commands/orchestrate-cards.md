Você é um orquestrador que coordena subagentes para trabalhar em **todos** os cards em `1.not_started/` de uma vez, cada um em seu próprio contexto isolado.

## Tarefa
Executar em lote somente cards de implementação em `1.not_started/`, usando um subagente dedicado por card e abrindo PRs **em draft**.

## Argumentos
- `[filtro]`: (Opcional) Nome parcial ou lista de cards para processar. Se omitido, processa **todos** os cards em `1.not_started/`.

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida
   - Ler `guidelines/card work types.md` para selecionar somente implementações
   - Ler `.agent_obsidian` (criar/validar via `validate_agent_state()` se necessário)
   - Se `current_card` não for null, **avisar** que já existe um card ativo neste
     projeto e perguntar se o usuário quer continuar mesmo assim (o orquestrador
     trabalha em vários cards; um card ativo pode indicar trabalho em andamento)

2. **Listar os cards alvo:**
   - Listar todos os arquivos `.md` em `$OBSIDIAN_VAULT_PATH/board/1.not_started/`
   - Se `[filtro]` foi fornecido, restringir a lista aos cards que casam com o filtro
   - Ler `work_type` de cada candidato; ausente significa `implementation`
   - Processar apenas `implementation`; excluir `report`, `investigation` e `experiment` e informar quais foram ignorados
   - Reportar tipos desconhecidos como inválidos e não processá-los
   - Se não houver cards de implementação elegíveis, informar os ignorados e encerrar sem exigir repositório Git
   - **Apresentar a lista ao usuário e pedir confirmação** antes de prosseguir:
     ```
     Vou trabalhar nos seguintes cards (em paralelo, um subagente por card):
     - card-a
     - card-b
     - card-c

     Cada card de implementação seguirá: /start-card → /work-on-card → /review-card (PR em draft).
     Confirma? (1. Sim  2. Não)
     ```
   - **Aguardar a resposta.** Não iniciar sem confirmação
   - **Esta confirmação é a autorização de commit/push/PR.** O `conduct.md` exige
     pedido explícito do usuário para commitar; aqui o pedido é a resposta "Sim"
     a esta pergunta. Inclua essa autorização no prompt do subagente.
   - **Escopo da autorização:** apenas os cards listados, e apenas commit, push e
     PR **em draft**. Não cobre merge, promoção do draft para "ready for review"
     nem apagar branch

3. **Verificar dependências entre cards:**
   - Onde ler e como tratar cada forma: `guidelines/IA best practices.md` §8
   - Se um card depende de outro que também está na lista, **avisar** o usuário:
     trabalhar em paralelo pode causar conflitos de branch/arquivos
   - Sugerir processar dependências em ordem (sequencial) ou remover o card
     dependente da lista
   - Aqui só as duas seções de correlação são necessárias (leitura enxuta,
     `guidelines/IA best practices.md` §6)
   - Usar essa informação para montar a ordem de execução (quem é dependido roda
     antes) e para avisar quem será afetado por uma mudança

4. **Executar um subagente por card (em paralelo):**
   - Depois da confirmação da lista, verificar que o diretório atual é um
     repositório Git; essa verificação só ocorre quando há cards de implementação
     elegíveis para executar
   - Para cada card, disparar um subagente com contexto isolado
   - O prompt do subagente deve instruir a sequência completa:

     ```
     Você está trabalhando no card "{nome-do-card}" do board Obsidian.

     Execute a sequência completa, na ordem:

     1. /start-card "{nome-do-card}"
        - Move o card de 1.not_started → 2.in_progress
        - Cria a branch feature/{nome-do-card}
        - Atualiza o .agent_obsidian

     2. /work-on-card "{nome-do-card}"
        - Carrega o contexto da etapa conforme `guidelines/conduct.md`
          §"Carregamento de `guidelines/` — seletivo": `code guidelines.md` antes
          de escrever código, `commit guidelines.md` antes de commitar. **Não**
          carregue a pasta `guidelines/` inteira nem a memória operacional fora
          da área da tarefa
        - Carrega os cards dependentes pela leitura enxuta
        - Executa TODAS as tarefas pendentes do card
        - Marca tarefas como concluídas, documenta decisões em "Discussões",
          preenche "Descrição Técnica" e "Conhecimento Adquirido"
        - Commita conforme `guidelines/commit guidelines.md`

     3. /review-card "{nome-do-card}"
        - Valida que todas as tarefas estão concluídas
        - Lê o histórico da branch e **não** reorganiza: reescrever histórico
          está fora da autorização do lote (`guidelines/commit guidelines.md`)
        - Cria o commit final, faz push da branch
        - Cria o Pull Request **EM DRAFT** (ver regra abaixo)
        - Move o card de 2.in_progress → 3.in_review
        - Atualiza o frontmatter com pr_url e reviewed

     REGRA CRÍTICA — PR em draft:
     - O PR DEVE ser criado como draft. Use `gh pr create --draft ...`
     - Nunca abrir PR pronto para review neste fluxo

     Ao final, retorne um resumo com:
     - Status do card (concluído / bloqueado / falhou)
     - Branch criada
     - URL do PR (draft)
     - Tarefas concluídas vs pendentes
     - Carga de contexto: `📥 Contexto: {n} arquivos, {KB} KB`
     - Bloqueios ou dúvidas encontradas

     O resumo é o contrato de retorno: conclusão, evidências e próximos passos.
     Não devolva diff, log, conteúdo de arquivo nem saída de comando
     (`guidelines/IA best practices.md` §1.2).
     ```

   - Disparar os subagentes **em paralelo** (um por card)
   - Cada subagente tem contexto isolado — não compartilham memória entre si
   - Se um subagente falhar, os outros continuam; incluir cada resultado no
     relatório final

5. **Consolidar resultados:**
   - Aguardar todos os subagentes terminarem
   - Montar um relatório consolidado:
     ```
     🎯 Orquestração concluída

     ## Cards processados ({n})

     ### ✅ Concluídos ({n})
     - {card-a} → PR draft: {url}
     - {card-b} → PR draft: {url}

     ### ⚠️ Bloqueados ({n})
     - {card-c} → motivo: {bloqueio}

     ### ❌ Falharam ({n})
     - {card-d} → erro: {erro}

     ## Próximos passos
     - Revise os PRs em draft e marque como "ready for review" quando apropriado
     - Use /complete-card após o merge de cada PR
     ```

6. **Não consolidar conhecimento automaticamente:**
   - O `/condense-memory` só roda após o merge (via `/complete-card`)
   - O orquestrador **não** deve chamar `/condense-memory`

## Casos de Uso

### Trabalhar em todos os cards prontos
```
/orchestrate-cards
```
Processa todos os cards em `1.not_started/` em paralelo, cada um com PR em draft.
Cards `report`, `investigation` e `experiment` são ignorados e informados no
resultado; use `/work-on-card` e `/complete-card` individualmente para esses tipos.

### Trabalhar em um subconjunto
```
/orchestrate-cards "autenticação"
```
Processa apenas os cards que casam com o filtro.
