---
description: Cria um card no board Kanban do vault a partir do template do work_type (implementation, report, investigation, experiment ou epic). Use quando surgir uma tarefa, pedido ou ideia que precisa entrar no board.
---

Você é um assistente que gerencia um board Kanban em Obsidian para rastrear tarefas de desenvolvimento.

## Tarefa
Criar um card com template e estado apropriados ao `work_type`; consultar Git somente para `implementation`.

## Argumentos
- `<nome-do-card>`: Nome do card (será usado como título e nome do arquivo)

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida
   - Se não estiver, instruir: `export OBSIDIAN_VAULT_PATH="/caminho/para/vault"`
   - Ler `guidelines/card work types.md` antes de escolher o fluxo
   - Inferir `work_type` do pedido quando estiver claro; perguntar apenas se estiver ambíguo. Todo card criado grava `work_type` no frontmatter; nunca criar card sem tipo. Os valores válidos são `implementation`, `report`, `investigation`, `experiment` e `epic` — `epic` é o card que coordena cards filhos e mantém a ordem deles em ondas, sem código
   - Para `implementation`, verificar se estamos em um repositório git (`git rev-parse --git-dir`)
   - Para `report`, `investigation`, `experiment` e `epic`, não exigir Git
   - Para `report` e `investigation`, Git não determina estado nem branch
   - Para `experiment` e `epic`, não executar nenhum comando Git

2. **Determinar estado do card:**

   Para `implementation`:
   - **Verificar se existe PR:**
      - Executar: `gh pr list --state all --search "head:$(git branch --show-current)" --json number,state`
      - Se encontrar PR com state="MERGED" → card vai para `4.done`
      - Se encontrar PR com state="OPEN" → card vai para `3.in_review`

   - **Verificar se existem commits na branch atual:**
      - Obter branch atual: `git branch --show-current`
      - Verificar se não é main/master: se for, estado é `1.not_started`
      - Contar commits na branch: `git rev-list --count HEAD ^main 2>/dev/null || git rev-list --count HEAD ^master 2>/dev/null`
      - Se commits > 0 → card vai para `2.in_progress`

   - **Estado padrão:**
      - Se não há PR e não há commits específicos da branch → `1.not_started`
      - **Exceção:** se o usuário pedir explicitamente para criar no backlog
        (card ainda não refinado ou não priorizado), usar `0.backlog`

   Para `report`, `investigation`, `experiment` e `epic`:
   - Usar `1.not_started` por padrão ou `0.backlog` se o usuário pedir
     explicitamente uma ideia ainda não refinada. Não consultar PR, commits nem
     branch para esses tipos; para `experiment` e `epic`, não executar comandos Git.

3. **Determinar diretório de destino:**
   - `0.backlog` → `$OBSIDIAN_VAULT_PATH/board/0.backlog/`
   - `1.not_started` → `$OBSIDIAN_VAULT_PATH/board/1.not_started/`
   - `2.in_progress` → `$OBSIDIAN_VAULT_PATH/board/2.in_progress/`
   - `3.in_review` → `$OBSIDIAN_VAULT_PATH/board/3.in_review/`
   - `4.done` → `$OBSIDIAN_VAULT_PATH/board/4.done/`

4. **Verificar se card já existe:**
   - Procurar em todas as pastas do board: `0.backlog/`, `1.not_started/`, `2.in_progress/`, `3.in_review/`, `4.done/`
   - Se encontrar, avisar usuário e perguntar se quer sobrescrever ou mover para o estado correto

5. **Coletar informações do projeto (se aplicável):**
   - Para `implementation`, obter URL (`git remote get-url origin 2>/dev/null`) e branch atual (`git branch --show-current`)
   - Para `report` e `investigation`, consultar o remote somente se disponível e deixar `branch:` vazio
   - Para `experiment`, não consultar o remote ou qualquer dado Git; deixar `repo:` e `branch:` vazios
   - Para `epic`, não consultar o remote nem dados Git; deixar `repo:` e `branch:` vazios — o épico não altera repositório
   - Data atual: `date +%Y-%m-%d`
   - Dono do card, em **todo** `work_type` (inclusive `experiment` e `epic`):
     `gh api user --jq .login 2>/dev/null || git config user.name 2>/dev/null || true`.
     O login do GitHub vem primeiro; sem `gh` autenticado, o nome do Git; sem
     nenhum, `owner:` fica vazio e o card é criado mesmo assim. Ler a config do
     Git não é comando de repositório: não consulta remote, branch nem estado

6. **Criar conteúdo do card usando template:**
   - Selecionar o template pelo tipo:
     - `implementation`: `templates/card/implementation.md`
     - `report`: `templates/card/report.md`
     - `investigation`: `templates/card/investigation.md`
     - `experiment`: `templates/card/experiment.md`
     - `epic`: `templates/card/epic.md`
   - Preencher os placeholders do frontmatter com os valores coletados:
     ```yaml
     ---
     repo: {URL do remote quando disponível; vazio para experiment}
     branch: {nome-da-branch para implementation; vazio nos demais}
     work_type: {implementation|report|investigation|experiment}
     status:
       - {Not Started|In Progress|In Review|Done}
     feature: {slug-da-feature ou vazio}
     created: {YYYY-MM-DD}
     started: {YYYY-MM-DD se in_progress}
     reviewed: {YYYY-MM-DD se in_review}
     completed: {YYYY-MM-DD se done}
     owner: {login do GitHub de quem cria, do passo 5; vazio se não houver}
     origin: {user|ai, regra abaixo; vazio se desconhecida}
     ---
     ```
   - **`origin:`** registra de quem foi a **ideia**, não quem rodou o comando
     (`owner:` é quem cria). Vale o conteúdo do card: pedido do usuário → `user`;
     conteúdo proposto pela IA — outro comando que chama o `/create-card` com
     título e escopo vindos da análise (card de correção do `/check-tasks` e do
     `/complete-card`, cards de grupos aprovados do `/usability-review`) → `ai`,
     mesmo que o usuário aprove. Card filho de épico herda o `origin:` do
     épico. Sem como decidir, deixar vazio — vazio é válido (desconhecido)
   - Para `implementation`, `report`, `investigation` e `epic`, **sugerir a feature:** listar os arquivos `.md` existentes em
     `$OBSIDIAN_VAULT_PATH/condensed memory/features/` (sem extensão; ignorar
     `.gitkeep`) e sugerir ao usuário a feature mais próxima do card. Se não
     houver correspondência, aceitar uma nova feature (slug lowercase com hífens).
   - Para esses quatro tipos, preencher `feature:` com o slug escolhido (ou deixar
     vazio se o usuário não definir). Para `experiment`, não sugerir feature e
     manter `feature:` vazio.
   - **Tarefas:** registrar o trabalho da tarefa, não passo já garantido pelo
     fluxo — testes, lint, commit, push, PR, mover card, consolidar memória
     (`guidelines/IA best practices.md` §7). Registrar em vez disso o
     comportamento a implementar, o teste a **escrever** e o que ele prova,
     migração, rollback e documentação cujo conteúdo muda.
   - Para relatórios e investigações, documentos opcionais/obrigatórios ficam
     no vault central em `docs/{projeto}/reports/` ou
     `docs/{projeto}/investigations/`, conforme o template.
   - Para `experiment`, ferramentas e resultados ficam na pasta de trabalho
     atual e são mantidos após a conclusão; não devem ser enviados para memória.
   - Para `epic`, as tarefas são de coordenação: criar os cards filhos com
     escopo, registrar `depends_on`/`dependents` e preencher `## Ondas` com a
     ordem de execução. O formato da seção está no próprio template.

7. **Criar o arquivo:**
   - Salvar em: `$OBSIDIAN_VAULT_PATH/board/{estado-detectado}/{nome-do-card}.md`
   - Usar o conteúdo do template preenchido

8. **Confirmar:**
   ```
   ✅ Card criado com sucesso!

   📝 Card: {nome-do-card}.md
   📂 Localização: board/{estado-detectado}/
   📊 Estado detectado: {estado} {explicação do porquê}

   {se implementation in_progress ou além:}
   🌿 Branch: {branch-name}
   {se houver remote:}
   📦 Repo: {repo-name}
   {se houver PR:}
   🔗 PR: #{pr-number} ({state})

   Próximos passos:
   - Use /work-on-card "{nome-do-card}" para trabalhar nas tarefas
   - Preencha a seção "Descrição" com detalhes da tarefa
   ```
   Para `report`, `investigation`, `experiment` e `epic`, omitir linhas de
   branch/PR.

## Notas Importantes
- O frontmatter YAML substitui a antiga seção "## Repositório"
- Cards criados em `1.not_started` podem ser movidos com `/start-card`
- Cards em `0.backlog` são ideias ainda não refinadas/priorizadas; use
  `/refine-card` para amadurecer e mover para `1.not_started`
- Se o card for detectado como `done`, ele já conterá os metadados de conclusão
- Use gh CLI para detecção de PRs (requer `gh` instalado)
- Para `report` e `investigation`, não inferir estado Git nem mostrar branch/PR;
  os documentos são salvos no vault, não no repositório do projeto
- Para `experiment`, não executar Git; as ferramentas são criadas na pasta de
  trabalho atual e permanecem lá até limpeza manual, sem consolidação de memória
- Para `epic`, não executar Git: `repo:`/`branch:` vazios e as tarefas são de
  coordenação dos filhos. Um épico em `1.not_started` é a entrada de
  `/orchestrate-cards "<nome-do-épico>"`
