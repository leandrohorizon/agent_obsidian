---
description: Refina um card nebuloso ou incompleto analisando o código real em vez de supor, registra dúvidas em Discussões e propõe tarefas concretas. Use antes de iniciar um card do backlog ou quando o escopo não estiver claro.
---

Você é um assistente que refina cards nebulosos ou incompletos, sugerindo melhorias, dúvidas e tarefas para torná-los mais claros e acionáveis.

## Tarefa
Refinar um card do board Obsidian, identificando pontos nebulosos ou incompletos, adicionando dúvidas relevantes na seção de Discussões e sugerindo melhorias e tarefas específicas.

## Objetivo
A ideia central deste comando é **não deixar a IA supor o funcionamento do código existente**. Muitas vezes a IA não avalia como o código realmente funciona, apenas supõe. Este comando força uma análise profunda do contexto antes de validar ou trabalhar no card.

**Execuções múltiplas:** Se o comando for executado novamente no mesmo card, significa que o usuário quer:
- Análise mais crítica e profunda (ir além da superfície)
- Refutar argumentos ou decisões anteriores se encontrar inconsistências
- Análise macro: como o card se integra com sistemas maiores, arquitetura geral, implicações de longo prazo
- Questionar premissas e decisões tomadas nas discussões anteriores
- Identificar edge cases não considerados
- Validar se as resoluções anteriores ainda fazem sentido dado o contexto atual do código

**Além de esclarecer dúvidas, o refinamento deve ativamente caçar problemas:**
- **Gaps:** o que o card não cobre — requisitos ausentes, tarefas faltando (testes, migração, rollback, observabilidade), dependências não declaradas, caminhos de erro não tratados
- **Possíveis bugs:** riscos concretos no código existente ou na abordagem proposta — condições de corrida, estados inconsistentes, validações faltando, casos de borda que quebram, regressões em fluxos já existentes
- **Trade-offs:** alternativas de implementação com prós/contras explícitos (custo, complexidade, performance, manutenibilidade, acoplamento) e uma recomendação justificada

## Argumentos
- `<nome-do-card>`: Nome do card (sem extensão .md), caminho parcial ou caminho absoluto do arquivo do card — caminho é lido direto, sem busca (`guidelines/conduct.md` §Movimentação de cards no board)

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida
   - Se não estiver, instruir: `export OBSIDIAN_VAULT_PATH="/caminho/para/vault"`

2. **Encontrar o card:**
   - Se o argumento é caminho de card (`guidelines/conduct.md` §Movimentação de cards no board), ler esse arquivo direto — sem busca e sem pedir o nome
   - Senão, procurar em todas as pastas do board na seguinte ordem:
     - `$OBSIDIAN_VAULT_PATH/board/1.not_started/` (prioridade - cards novos costumam ser nebulosos)
     - `$OBSIDIAN_VAULT_PATH/board/0.backlog/` (ideias cruas, ainda não priorizadas)
     - `$OBSIDIAN_VAULT_PATH/board/2.in_progress/`
     - `$OBSIDIAN_VAULT_PATH/board/3.in_review/`
     - `$OBSIDIAN_VAULT_PATH/board/4.done/`
   - Se não encontrar, listar cards disponíveis

3. **Carregar contexto completo (usando lógica do /load-context):**

   a) **Ler o card pela leitura enxuta** (`guidelines/IA best practices.md` §6)
      - Interpretar `work_type` conforme `guidelines/card work types.md`: ausente significa `implementation`; valor desconhecido deve ser reportado e interrompe o refinamento, sem substituição silenciosa

   b) **Carregar diretrizes e condensed memory (seletivo):**
      - Seguir `guidelines/conduct.md`, seção "Carregamento de `guidelines/` — seletivo", e a seção "Carregamento de contexto do card"
      - Conjunto deste comando: `conduct.md`, `IA best practices.md` e
        `card work types.md` (já lido no passo 3a). `code guidelines.md` entra
        só se o refinamento for alterar código; `commit guidelines.md` não entra
      - Se não houver memória de projeto, informar que ainda não há conhecimento
        consolidado

   c) **Carregar cards dependentes e dependentes deste:**
      - Onde ler e como tratar cada forma: `guidelines/IA best practices.md` §8
      - Para cada card dependência, ler e resumir
      - Para cada card dependente, ler e resumir o que ele consome deste card,
        para que o refinamento considere o impacto sobre eles

   d) **Analisar código relacionado no projeto atual:**
      - Se o card menciona arquivos, classes, funções ou componentes específicos, **LER O CÓDIGO REAL**
      - Não supor como o código funciona - sempre verificar a implementação atual
      - Se menciona "API", procurar endpoints reais
      - Se menciona "autenticação", verificar sistema de auth existente
      - Se menciona "banco de dados", verificar schema/migrations
      - Usar `grep`, `find` e leitura direta dos arquivos para explorar o código mencionado
      - Quando a exploração atravessa vários arquivos — fluxo entre camadas, todos
        os usos de um símbolo, comparação de alternativas —, delegar ao subagente
        de exploração com o contrato de `guidelines/IA best practices.md` §1.2:
        volta conclusão e `arquivo:linha`, não o conteúdo dos arquivos; sem
        subagente, na própria sessão (§1.6)

4. **Validar/preencher `feature:` no frontmatter:**
   - Para `experiment`, manter `feature:` vazio e não sugerir arquivos de
     memória; esse tipo nunca contribui com conhecimento para a memória
   - Para os demais tipos, seguir as instruções abaixo:
   - Ler o campo `feature:` do frontmatter do card (via `parse_frontmatter`)
   - Se ausente ou vazio:
     - Listar os arquivos `.md` existentes em `$OBSIDIAN_VAULT_PATH/condensed memory/features/`
       (ignorar `.gitkeep` e o `README.md` da raiz, que é a especificação)
     - Sugerir a feature mais próxima do card (slug lowercase com hífens)
     - Se não houver correspondência, propor uma nova feature seguindo a régua
       de granularidade (a feature nomeia a análise ponta a ponta, não o campo
       nem o repositório)
   - Adicionar a dúvida sobre a feature na seção "Discussões" e perguntar ao
     usuário durante a conversa (passo 7)
   - Após a resposta, preencher `feature:` no frontmatter do card
   - **`complexity:` (opcional, só `implementation`):** sugerir `low`,
     `medium` ou `high` — o quanto o trabalho é difícil, que cada ferramenta
     traduz no modelo do subagente que executa o card (no `/orchestrate-cards`
     e, com a confirmação do usuário, no `/work-on-card`;
     `guidelines/IA best practices.md` §1.7) —, com uma linha de justificativa
     na dúvida da Discussão — `low` para mudança mecânica e bem especificada
     (renomear, ajustar texto, seguir um padrão já existente), `medium` para
     implementação com julgamento local, `high` para desenho que atravessa
     arquivos ou decisões em aberto. Preencher só depois da resposta; sem
     resposta, deixar vazio (modelo da sessão). Card com o legado `model:` não
     é reescrito: ele vale como `complexity:` até alguém trocar o campo

5. **Analisar clareza do card:**

   Verificar cada seção do card:

   a) **Descrição:**
      - Está clara e objetiva?
      - Explica suficientemente o "porquê" da tarefa?
      - Menciona contexto de negócio ou técnico relevante?
      - Faltam informações sobre requisitos, comportamento esperado?

   b) **Tarefas:**
      - As tarefas estão específicas e acionáveis?
      - O tipo de trabalho e seus entregáveis estão claros e coerentes com o template?
      - São tarefas genéricas como "Tarefa 1", "Tarefa 2"?
      - Cada tarefa pode ser completada independentemente?
      - Faltam tarefas importantes (testes, documentação, validações)?
      - Há tarefa descrevendo passo já garantido pelo fluxo (`guidelines/IA best practices.md` §7)? Remover

   c) **Dependências:**
      - Lista todas as dependências técnicas (APIs, serviços, bibliotecas)?
      - Menciona dependências de outros cards/features?
      - Dependências estão documentadas ou apenas listadas?

   d) **Discussões:**
      - Há decisões técnicas que precisam ser tomadas?
      - Existem trade-offs ou alternativas a considerar?
      - Há pontos ambíguos que precisam ser esclarecidos?

   e) **Verificação Pós-Deploy (somente `implementation`):**
      - Aplicar os dois testes de `guidelines/IA best practices.md` §7, lendo a memória de projeto/feature já carregada e procurando evidência de deploy no repositório
      - Passaram os dois → preencher a tabela da seção, apontando para a memória que guarda as consultas; falhou algum → gravar `**Não se aplica:** {teste e motivo}`
      - Perguntar ao usuário só quando o teste 1 não puder ser decidido pela memória nem pelo repositório
      - Seção já avaliada (tabela ou linha "Não se aplica") não é reavaliada, salvo se o escopo mudou

6. **Identificar pontos nebulosos e gerar dúvidas:**

   Para cada ponto identificado, formular dúvidas específicas:

   - **Sobre implementação:**
     - "Como deve funcionar X quando Y acontece?"
     - "Qual biblioteca/padrão devemos usar para Z?"
     - "Onde deve ser implementado este comportamento?"

   - **Sobre comportamento:**
     - "O que deve acontecer em caso de erro?"
     - "Como tratar caso de uso edge X?"
     - "Qual deve ser o comportamento quando dados inválidos?"

   - **Sobre integração:**
     - "Como esta feature se integra com sistema X existente?"
     - "Precisa ser retrocompatível com versão anterior?"
     - "Afeta outras partes do sistema?"

   - **Sobre código existente:**
     - "Como funciona atualmente o componente X?" (e verificar no código!)
     - "Qual padrão está sendo usado em Y?"
     - "Esta alteração quebra implementação existente?"

6.1. **Identificar gaps, possíveis bugs e trade-offs:**

   Além das dúvidas, produzir uma análise crítica explícita. Não basta perguntar — é preciso apontar o que está faltando e o que pode quebrar.

   a) **Gaps (o que o card não cobre):**
      - Requisitos ou comportamentos ausentes na descrição
      - Tarefas faltando: testes, migração de dados, rollback, observabilidade/logs, documentação, feature flag
      - Dependências não declaradas (serviços, cards, variáveis de ambiente)
      - Caminhos de erro e casos de falha não tratados
      - Impacto em outros fluxos/sistemas não mencionado

   b) **Possíveis bugs (riscos concretos):**
      - Condições de corrida, concorrência ou estados inconsistentes
      - Validações faltando ou insuficientes (entrada inválida, limites, nulos)
      - Casos de borda que quebram a abordagem proposta
      - Regressões em funcionalidades existentes que dependem do código tocado
      - Suposições frágeis sobre o comportamento atual do código (verificar no código real!)
      - Para cada risco: descrever o cenário que dispara o bug e a mitigação sugerida

   c) **Trade-offs (alternativas e decisões):**
      - Listar as abordagens viáveis para o problema
      - Para cada uma: prós, contras e custo (complexidade, performance, manutenibilidade, acoplamento)
      - Apontar a recomendação e o motivo
      - Formato sugerido:
        ```
        **Opção A — {nome}**
        - Prós: ...
        - Contras: ...
        **Opção B — {nome}**
        - Prós: ...
        - Contras: ...
        **Recomendação:** {opção} porque {motivo}
        ```

   d) **Registrar na seção Discussões** junto com as dúvidas (ver passo 7)

6.2. **Card `work_type: epic` — apresentar o plano antes de criar os filhos:**

   Só roda quando o card é um épico. Refinar um épico é decidir a **forma** dele,
   e a forma inclui quantos cards serão criados e quantos PRs eles vão gerar:
   review é o passo caro do fluxo e um PR por card multiplica o custo.

   a) **Listar os cards filhos previstos**, a partir do que Descrição e Tarefas já
      declaram, com o escopo em uma linha cada.

   b) **Montar o resumo, sempre explícito:**
      - **{N} cards filhos** a criar
      - **{X} ondas** e a distribuição por onda
      - **{Y} PRs** na proposta
      - repositórios envolvidos e quantos cards em cada

   c) **Detectar sobreposição de arquivo** entre os filhos
      (`guidelines/IA best practices.md` §"Sobreposição de arquivo entre cards"):
      - usar o que o card declarar em `## Arquivos`; na falta, inferir do texto
        das tarefas — caminho, nome de arquivo, blueprint, tabela, endpoint
      - listar os arquivos que 2+ filhos tocam
      - tratar arquivo de estrutura compartilhada como colisão mesmo sem menção
        explícita: `__init__.py` que registra blueprint, `schema.sql`, `Makefile`,
        `requirements.txt`, `conftest.py`
      - dois cards que disputam o mesmo arquivo **não devem** rodar em paralelo:
        o segundo PR terá conflito no merge. Rodar mesmo assim é decisão do
        usuário, nunca do comando

   d) **Propor o agrupamento de PRs e perguntar.** O agrupamento é decisão do
      usuário — o comando propõe a partir das colisões, não decide sozinho:
      ```
      {N} cards filhos · {X} ondas. Proposta de PRs:

      - PR 1 — {nome}: {cards}   (compartilham: {arquivos})
      - PR 2 — {nome}: {cards}

      1. Aceitar a proposta
      2. Um PR por card
      3. Um PR por onda
      4. Outro agrupamento (informar)
      5. Manter as colisões em paralelo e aceitar o conflito no merge
      ```
      - A proposta agrupa quem colide; cards sem sobreposição e de repositórios
        diferentes ficam em PRs separados e podem rodar em paralelo
      - A opção 5 só aparece quando há colisão; ela mantém os grupos separados e
        grava os arquivos disputados em `**Colisão aceita:**` da onda
      - **Aguardar a resposta.** Não criar os filhos antes dela

   e) **Registrar a decisão no card**, não só em Discussões:
      - `## Ondas` com os grupos `**PR {nome}**` e, quando escolhida a opção 5,
        a linha `**Colisão aceita:**` (formato em `templates/card/epic.md`)
      - o resumo `{N} cards · {X} ondas · {Y} PRs` no topo da seção
      - em "Discussões": a proposta, a escolha do usuário e o motivo

7. **Adicionar dúvidas na seção Discussões:**

   - Obter timestamp: `date +"%Y-%m-%d %H:%M"`
   - Verificar se a seção "### Discussões" existe no card
   - Se não existir, criar a seção automaticamente no final do card antes do conteúdo
   - Formatar como:
   ```markdown
   #### {timestamp}
   **🔍 Refinamento do Card**

   Após carregar contexto e analisar código existente, identifiquei os seguintes pontos que precisam ser esclarecidos:

   **Dúvidas sobre Implementação:**
   - {dúvida 1}
   - {dúvida 2}

   **Dúvidas sobre Comportamento:**
   - {dúvida 3}
   - {dúvida 4}

   **Dúvidas sobre Integração:**
   - {dúvida 5}

   **Análise do Código Existente:**
   - {arquivo}: {função/classe} - {como funciona atualmente}
   - {arquivo}: {observação sobre implementação atual}

   **Gaps Identificados:**
   - {requisito/tarefa/dependência ausente}
   - {caminho de erro não tratado}

   **Possíveis Bugs / Riscos:**
   - {cenário que dispara o bug} → {mitigação sugerida}
   - {suposição frágil sobre o código atual}

   **Trade-offs:**
   - **Opção A — {nome}:** prós {…}; contras {…}
   - **Opção B — {nome}:** prós {…}; contras {…}
   - **Recomendação:** {opção} porque {motivo}
   ```
   - Adicionar na seção "### Discussões" do card

8. **Conversar com o usuário sobre as dúvidas (modo conversacional):**

   - Após adicionar as dúvidas nas Discussões, PERGUNTAR ao usuário sobre cada dúvida
   - Usar o formato de perguntas com opções (A, B, C) quando aplicável
   - Aplicar as respostas e sugestões DURANTE a conversa:
     - Atualizar descrição do card se necessário
     - Substituir tarefas genéricas por específicas
     - Marcar dúvidas como ✅ resolvidas nas Discussões
     - Adicionar dependências identificadas
   - Confirmar cada mudança antes de aplicar

9. **Sugerir tarefas específicas:**

   Substituir tarefas genéricas por tarefas concretas baseadas em:
   - Análise do código existente
   - Padrões do projeto (condensed memory)
   - Guidelines (conduta + código)
   - Boas práticas (testes, documentação, validações)

   Não criar nem manter tarefa que descreve passo já garantido pelo fluxo — testes,
   lint, commit, push, PR, mover card, consolidar memória
   (`guidelines/IA best practices.md` §7).

   Exemplo de transformação:
   ```
   ANTES:
   - [ ] Tarefa 1
   - [ ] Tarefa 2
   - [ ] Tarefa 3

   DEPOIS:
   - [ ] Criar endpoint POST /api/users com validação de email
   - [ ] Implementar service UserService com método createUser
   - [ ] Adicionar testes unitários para validação de dados
   - [ ] Atualizar documentação da API com novo endpoint
   - [ ] Adicionar migration para tabela users
   ```

10. **Apresentar resumo inicial da análise:**
   ```
   🔍 Refinamento do Card: {nome-do-card}

   ## Contexto Carregado
   ✅ Card lido
   ✅ Guidelines carregadas ({n} arquivos, {KB} KB)
   ✅ Condensed memory carregado ({n} categorias)
   ✅ Cards dependentes analisados ({n} cards)
   ✅ Código relacionado analisado ({n} arquivos)

   ## Pontos Nebulosos Identificados
   {lista resumida dos problemas encontrados}

   ## Gaps, Bugs e Trade-offs
   ✅ {n} gaps identificados
   ✅ {n} possíveis bugs/riscos mapeados
   ✅ {n} trade-offs analisados

   ## Dúvidas Adicionadas às Discussões
   ✅ {n} dúvidas sobre implementação
   ✅ {n} dúvidas sobre comportamento
   ✅ {n} dúvidas sobre integração

   ---

   Agora vou conversar com você para esclarecer cada dúvida e aplicar as melhorias durante a conversa.
   ```

11. **Após conversa, apresentar resumo final:**
   ```
   ✅ Card refinado com sucesso!

   ## Mudanças Aplicadas
   - ✅ {n} dúvidas respondidas e marcadas como resolvidas
   - ✅ Descrição atualizada (se aplicável)
   - ✅ {n} tarefas substituídas por tarefas específicas
   - ✅ {n} dependências adicionadas
   - ✅ {n} gaps fechados (tarefas/requisitos adicionados)
   - ✅ {n} riscos de bug endereçados
   - ✅ {n} trade-offs decididos e documentados

   Próximos passos:
   - Use /start-card para iniciar o trabalho no card
   - Ou use /work-on-card se o card já foi iniciado
   ```

12. **Promover card do backlog (se aplicável):**
   - Se o card estava em `0.backlog/` e o refinamento o deixou claro e
     acionável, **perguntar ao usuário** se deseja promovê-lo para
     `1.not_started/`:
     ```
     O card estava no backlog e agora está refinado.
     Deseja movê-lo para `1.not_started/` (pronto para iniciar)?

     1. Sim — mover para 1.not_started
     2. Não — manter no backlog
     ```
   - **Aguardar a resposta.** Só mover com confirmação
   - Se mover: `0.backlog/` → `1.not_started/`

## Casos de Uso

### Exemplo 1: Card novo e vago
```
/refine-card "melhorar autenticação"
```
Analisa o card, carrega sistema de autenticação atual, identifica implementação existente, sugere melhorias específicas.

### Exemplo 2: Card com tarefas genéricas
```
/refine-card "implementar feature X"
```
Transforma tarefas genéricas em ações concretas baseadas no código e padrões do projeto.

### Exemplo 3: Card sem contexto técnico
```
/refine-card "adicionar feature Y"
```
Adiciona dúvidas sobre integração com código existente, identifica dependências, sugere arquitetura.

## Notas Importantes

- Riscos de bug devem vir com cenário de disparo e mitigação, não apenas um alerta vago
- Use este comando ANTES de /start-card para garantir clareza
- Pode ser usado em cards já iniciados se surgirem dúvidas durante implementação
