---
description: Executa as tarefas pendentes de um card em andamento conforme o work_type, carregando só o contexto da etapa, marcando o progresso no card e commitando cada unidade em implementation. Use para trabalhar no card atual ou num card indicado.
---

Você é um assistente que gerencia um board Kanban em Obsidian e executa tarefas de desenvolvimento.

## Tarefa
Trabalhar em um card do board Obsidian, lendo o contexto que cada etapa exige (card + diretrizes da etapa + condensed memory + dependências) e executando as tarefas conforme o `work_type`.

## Argumentos
- `<nome-do-card>`: (Opcional) Nome do card (sem extensão .md), caminho parcial ou caminho absoluto do arquivo do card — caminho é lido direto, sem busca (`guidelines/conduct.md` §Movimentação de cards no board). Se não fornecido, usa o card do `.agent_obsidian`

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida
   - Ler `guidelines/card work types.md`

2. **Determinar qual card trabalhar:**
   - Se `<nome-do-card>` foi fornecido como argumento, usar ele: caminho de card é lido direto (passo 3); nome é buscado
   - Sem argumento **no vault** (diretório atual = `vault_path`): pedir ao usuário o card, sem ler o `.agent_obsidian` (`guidelines/conduct.md` §Sessões paralelas)
   - Sem argumento **fora do vault**:
     - Tentar ler `.agent_obsidian` no diretório atual
     - Se arquivo existe e tem `current_card` não-null, usar `current_card.path` diretamente (não precisa buscar!)
     - Se não existe ou `current_card` é null, pedir ao usuário o nome do card

3. **Ler o card:**
   - Se veio do `.agent_obsidian`, usar o path direto
   - Se o argumento é caminho de card (`guidelines/conduct.md` §Movimentação de cards no board), ler esse arquivo direto — sem busca e sem pedir o nome
   - Se foi passado nome, procurar em `$OBSIDIAN_VAULT_PATH/board/2.in_progress/` (e outros diretórios se necessário)
   - Ler o card **uma vez**, pela **leitura enxuta** (`guidelines/IA best practices.md` §6), e guardar o resumo da leitura: tarefas pendentes, seção do entregável, decisões que valem
   - Comando preferido: `python "{vault}/scripts/measure-context.py" view --path "{card}"`, com `{vault}` = `vault_path` do `.agent_obsidian` (ou `$OBSIDIAN_VAULT_PATH`) — devolve frontmatter, seções canônicas e só as tarefas pendentes, com uma linha dizendo o que omitiu. A leitura manual por `view_range` só quando Python não estiver disponível, e então **por seção nomeada**, nunca em faixas contíguas (`[1,180]`, `[180,370]`…), que recompõem o arquivo inteiro
   - **Sempre ler o card aqui**, mesmo que `/start-card` tenha acabado de rodar — este é o comando que trabalha no card, e o card pode ter mudado desde o início
   - Não reler o card inteiro para marcar tarefa ou registrar discussão: reler **só a seção que vai ser editada** (`--section {nome}` ou `view_range` da faixa) — `guidelines/conduct.md` §"Carregamento de contexto do card"
   - Card sem `work_type` é `implementation`; valor desconhecido interrompe o trabalho explicitamente
   - Resolver o projeto do card (exceto `experiment` e `epic`):
     `python "{vault}/scripts/resolve_card_project.py" --card "{card}"` — dá a
     memória de projeto do passo 4b e o `project_path`; card sem `repo:` (código 3) pergunta o repositório — `guidelines/conduct.md` §"Carregamento de contexto do card". Com
     `same_as_cwd: false`, seguir `guidelines/conduct.md` §Card de outro projeto:
     todo comando Git deste comando (branch, commit, arquivos alterados do passo 9)
     roda com `git -C "{project_path}"`, e código, testes e lint são os de
     `{project_path}`
   - Para `implementation`, verificar que `{project_path}` é repositório Git e confirmar a branch do card
   - Para `report` e `investigation`, não exigir Git, trocar branch ou fazer pull
   - Para `experiment`, não executar nenhum comando Git; a pasta atual é o espaço de trabalho do experimento
   - Para `epic`, não exigir Git, não trocar branch e não fazer pull: o trabalho é manter os cards filhos e a seção `## Ondas` do próprio épico

3.1. **Complexidade do card (`complexity:`) → modelo:**
   - Ler `complexity: low | medium | high`; sem ele, o legado
     `model: haiku | sonnet | opus` vale como `low | medium | high`. Com os dois
     campos, vale `complexity:`
   - Traduzir em `{model}` pela tabela de `guidelines/IA best practices.md`
     §1.7. No Claude Code: `low` = `haiku`, `medium` = `sonnet`, `high` = `opus`
   - Campo vazio → seguir no passo 4, nesta sessão, sem perguntar
   - Valor fora da lista → avisar numa linha e seguir nesta sessão
   - Ferramenta sem subagente com modelo próprio
     (`guidelines/IA best practices.md` §1.6) → avisar numa linha que o campo
     não pode ser aplicado e seguir nesta sessão
   - Recebido com a instrução "modelo já decidido" (é o subagente disparado
     abaixo) → não perguntar de novo; seguir no passo 4
   - Senão, **perguntar antes de carregar o contexto** — a sessão não troca o
     próprio modelo (`guidelines/IA best practices.md` §1.5):
     ```
     O card tem complexidade `{complexity}` (modelo `{model}`). Onde executar as tarefas?

       1. Num subagente com `{model}` — trabalha sozinho e devolve um resumo;
          dúvida que travar o trabalho volta para esta conversa
       2. Aqui, nesta conversa, com o modelo atual
     ```
   - **Aguardar a resposta.** A escolha vale para esta execução do comando
   - **Opção 2:** seguir no passo 4
   - **Opção 1:** não carregar diretrizes nem memórias nesta sessão — o
     subagente carrega. Disparar um subagente com `model: {model}` e o prompt:
     ```
     Execute o /work-on-card "{caminho absoluto do card}" — modelo já decidido:
     execute nesta sessão, sem perguntar sobre o modelo. Diretório de trabalho:
     {diretório atual}.

     Você não fala com o usuário. Diante de decisão que só ele pode tomar,
     pare antes de agir, registre a dúvida em "### Discussões" do card e
     devolva-a.

     Ao final, retorne: tarefas concluídas vs pendentes, commits feitos
     (hash e assunto), dúvidas que pararam o trabalho, bloqueios e a linha
     `📥 Contexto: {n} arquivos, {KB} KB`. Não devolva diff, log, conteúdo de
     arquivo nem saída de comando (`guidelines/IA best practices.md` §1.2).
     ```
     - Com dúvida no retorno: perguntar ao usuário, registrar a resposta em
       "### Discussões" e disparar o subagente de novo, com o mesmo modelo e
       sem repetir a pergunta do modelo
     - Sem dúvida: pular os passos 4 a 9 e apresentar o passo 10 a partir do
       resumo, sem reler o card

4. **Carregar contexto da etapa (seletivo):**

   a) **Diretrizes:** seguir a seção "Carregamento de `guidelines/` — seletivo"
      de `guidelines/conduct.md`. Neste comando: `conduct.md` e
      `IA best practices.md` sempre; `card work types.md` já foi lido no passo 1;
      `code guidelines.md` antes da primeira alteração de código;
      `commit guidelines.md` antes do primeiro commit (passo 6). Não varrer a
      pasta `guidelines/` e não reler o que já está na sessão.

   b) **Memória de projeto e feature:** `guidelines/conduct.md`
      §"Carregamento de contexto do card". Memória já lida nesta sessão e sem
      alteração não é relida.

   c) **Cards dependentes e dependentes deste:**
      - Onde ler e como tratar cada forma: `guidelines/IA best practices.md` §8
      - Ler cada card referenciado; card em `4.done/` ou `5.archived/` já lido
        nesta sessão **não é relido** (é estável)
      - Considerar o impacto nos dependentes antes de alterar contratos,
        decisões ou tarefas

   d) **Template do card:** estrutura esperada do `work_type` — seções comuns
      (Descrição, Tarefas, Discussões) e a seção de entregável do tipo
      (`templates/card/`)

   e) **Memória operacional:** é o **único** comando que a carrega.
      - O nome do arquivo é o índice (`git.md`, `github.md`, `shell.md`,
        `vscode.md`, `adb.md`, `gradle.md`, `docker.md`, `windows.md`,
        `mermaid.md`): ler **só as áreas que a tarefa toca**, mais `git.md`
        quando a etapa usa Git. Área que a tarefa não toca não é lida — a pasta
        inteira é carga sem uso.
      - Para `experiment`, não registrar entradas de memória operacional;
        resultados e aprendizados ficam somente no card.
      - Path: `{vault_path}/condensed memory/operational/`, derivado do
        `.agent_obsidian` (não há chave própria no estado). Usar `vault_path`; se
        o estado não existir, usar `$OBSIDIAN_VAULT_PATH`.
      - Não confundir com o `README.md` de `condensed memory/`, que é a
        especificação e só se lê ao criar ou editar uma entrada.
      - Se a pasta não existir, seguir sem aviso: ela não é versionada e nasce na
        primeira entrada gravada. Criar o arquivo de área com o cabeçalho
        `# Operacional — {area}` quando houver entrada para gravar.
      - A escala é `fato | verificado`: aplicar as duas (`fato` como
        observação). Escolha sem baseline que o usuário pediu é acordo
        (`condensed memory/agreements/`, `conduct.md` §Acordos de trabalho), não
        entrada operacional.
      - Reler a área antes de aplicar ou substituir uma entrada, mesmo que já
        tenha sido lida nesta sessão (`conduct.md` §Leitura de arquivos).

      **Protocolo de fallback (captura operacional):** não se aplica a
      `experiment`.
      1. Aplicar a abordagem padrão.
      2. Se ela **não atender aos requisitos** (erro, saída errada, requisito não
         cumprido), tentar a alternativa.
      3. Se a alternativa **passar**, gravar a entrada na área correspondente,
         seguindo `condensed memory/README.md` §Memória operacional: título =
         situação (não o comando), `Situação`, `Padrão`, `Falhou porque`,
         `Alternativa`, `Evidência`, `Confiança`, `Escopo`, `Validado em`,
         `Origem`.
      4. Sem o par `padrão falhou` → `alternativa passou`, **não** gravar
         `verificado`; no máximo `fato` para a observação isolada. Escolha sem
         baseline que ninguém pediu não é gravada.
      5. Respeitar o teto de ~40 linhas por arquivo: podar ou fundir antes de
         acrescentar. Entrada que deixou de valer é **removida na hora**.
      6. Nunca gravar segredo, credencial, dado pessoal, conteúdo de cliente ou
         payload real — registrar o mecanismo e a forma do erro.

   f) **Reportar a carga:** `📥 Contexto: {n} arquivos, {KB} KB — {lista}`, com
      diretrizes, memórias, áreas operacionais e temas de acordo
      (`condensed memory/agreements/`) carregados. É a linha que
      `scripts/measure-context.py` compara entre sessões
      (`guidelines/IA best practices.md` §9).

5. **Analisar tarefas:**
   - Identificar todos os checkboxes `- [ ]` na seção `### Tarefas` do card
     (a seção `### Verificação Pós-Deploy` é executada pelo `/complete-card`,
     depois do deploy — não é tarefa deste comando, mas, se o trabalho revelar
     comportamento observável em execução que ela não cobre, ou tornar um item
     obsoleto, atualizar a seção e registrar o motivo em Discussões, sem pedir
     licença — `guidelines/IA best practices.md` §7)
   - Listar as tarefas pendentes
   - Priorizar tarefas não completadas

6. **Executar as tarefas:**
   - Para cada tarefa pendente:
     - Explicar o que vai fazer
     - Executar a tarefa (ler código, fazer alterações, rodar testes, etc.)
     - Exploração que atravessa vários arquivos, log volumoso ou comparação de alternativas vai para o subagente de exploração, com o contrato de retorno de `guidelines/IA best practices.md` §1.2 — volta conclusão e `arquivo:linha`, não o conteúdo; sem subagente, na própria sessão (§1.6)
     - `report`: não alterar código do projeto; produzir o documento solicitado em `docs/{projeto}/reports/` dentro do vault e registrar o caminho no card
     - `investigation`: tratar o código do projeto como somente leitura; registrar evidências, conclusões, incertezas e referências no card; documento opcional em `docs/{projeto}/investigations/` dentro do vault
     - `experiment`: criar ferramentas pequenas somente na pasta de trabalho atual; não executar Git, alterar outro projeto ou escrever na condensed memory; testes são opcionais e, quando úteis, devem ser locais e seguros; registrar caminho relativo, instruções de uso e resultado observado no card
     - `epic`: criar e atualizar os cards filhos (escopo, tarefas, `depends_on`/`dependents`) e manter `## Ondas` coerente com eles; cada filho herda o `origin:` do épico (épico sem `origin:`, filho sem `origin:`); não alterar código de projeto, não executar Git e não escrever em memória
     - Se uma investigação identificar trabalho de implementação, criar um card relacionado com `work_type: implementation` e `origin: ai` (a ideia veio da investigação); não converter este card nem alterar código
     - Marcar checkbox como completo `- [x]` no card
     - Atualizar seção "Discussões" com decisões tomadas
     - Somente para `implementation`, commitar cada unidade lógica conforme `guidelines/commit guidelines.md` — ler a diretriz **antes do primeiro commit**, ela não vem no carregamento inicial

7. **Documentar o trabalho no card:**
   - `implementation`: preencher "### Descrição Técnica do que Foi Feito" e "### Conhecimento Adquirido pela IA"
   - `report`: preencher "### Documento Produzido" (caminho) e "### Fontes e Referências"
   - `investigation`: preencher "### Descobertas e Conclusões", "### Referências" e "### Conhecimento Adquirido pela IA"
   - `experiment`: preencher "### Ferramenta e Resultado" (como usar, caminhos relativos e resultado observado)
   - `epic`: não há seção de entregável. O resultado do épico é o board: cards filhos criados e `## Ondas` preenchida. Registrar em "Discussões" as decisões de escopo e de ordem
   - Registrar decisões em "### Discussões"
   - **Antes de acrescentar à "### Discussões", conferir o teto de ~15 KB (~150 linhas).**
     Se estourou, compactar na mesma edição (`guidelines/IA best practices.md` §7):
     decisão que vale → mover para "Descrição Técnica" ou "Conhecimento Adquirido";
     entrada da IA superada → fundir numa entrada datada dizendo o que absorveu.
     Entrada escrita pelo usuário não é apagada sem perguntar. Registrar a
     compactação na própria entrada

8. **Seguir as guidelines:**
   - Aplicar princípios SOLID, DRY, KISS
   - Nomenclatura clara e descritiva
   - Funções pequenas e focadas
   - Tratamento adequado de erros
   - Escrever ou atualizar testes quando necessário
   - Para `experiment`, manter o escopo na ferramenta isolada da pasta atual; nenhuma alteração deve ser promovida para outro projeto

9. **Validar o resultado:**
   - Para `report` e `investigation`, não executar testes/lint nem modificar código do projeto
   - Para `experiment`, testes automatizados são opcionais; quando forem úteis, validar apenas a ferramenta criada com execução local segura. Não executar comandos Git, testes do projeto hospedeiro ou lint fora da pasta do experimento
   - Para `epic`, não há código: não rodar testes nem lint. Validar o board — cada card filho existe, tem `work_type` válido, aponta para o épico em `depends_on` e aparece em `## Ondas`
   - Para `implementation`, obter a lista de arquivos alterados: `git status --porcelain` e `git diff --name-only`
   - As regras de escopo de suíte e lint abaixo aplicam-se somente a `implementation`:
   - **Avaliar o tamanho da suíte** antes de decidir o escopo (ex: `ls **/*_spec.rb | wc -l`, `find . -name "*.test.*" | wc -l`)
     - **Suíte pequena/rápida** (poucas dezenas de arquivos ou roda em segundos): rodar tudo, é mais seguro e pega quebras em consumidores do código alterado
     - **Suíte grande/lenta** (centenas de arquivos ou minutos de execução): restringir aos arquivos modificados
   - **Escopo restrito - testes:**
     - Rodar o spec do arquivo alterado (ex: `app/models/foo.rb` → `spec/models/foo_spec.rb`)
     - Se o arquivo alterado for um teste, rodar apenas esse teste
     - Se alterou interface pública ou assinatura, rodar também os specs dos consumidores diretos
     - Ex: `bundle exec rspec <specs>`, `npx jest <arquivos>`
   - **Escopo restrito - lint:** apenas nos arquivos modificados
     - Ex: `bundle exec rubocop <arquivos>`, `npx eslint <arquivos>`
   - Se surgirem falhas em arquivos que você não modificou, documentar na seção "Discussões" e não corrigir sem alinhar com o usuário

10. **Status final:**
   ```
   ✅ Trabalho em progresso no card: nome-do-card

   📋 Tarefas completadas: X/Y
   - [x] Tarefa 1
   - [x] Tarefa 2
   - [ ] Tarefa 3 (pendente)

   📥 Contexto: {n} arquivos, {KB} KB — {lista}

   📝 Alterações documentadas no card
   💡 Conhecimento registrado

   Próximos passos:
   - Continue trabalhando; quando todas as tarefas estiverem completas, use /review-card para implementation ou /complete-card para report, investigation e experiment
   - Etapa concluída: abra sessão nova para a próxima (`guidelines/IA best practices.md` §1.3). O card é a ponte, não o histórico do chat
   ```

## Notas Importantes
- Se encontrar bloqueios, documente na seção "Discussões" e pergunte ao usuário
