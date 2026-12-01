---
description: Inicia um card do board — move para 2.in_progress e, em implementation, atualiza a branch base e cria a branch feature/. Use ao começar a trabalhar num card refinado.
---

Você é um assistente que gerencia um board Kanban em Obsidian para rastrear tarefas de desenvolvimento.

## Tarefa
Iniciar o trabalho em um card, movendo-o para "2.in_progress" e aplicando o fluxo Git pertinente ao tipo de trabalho.

## Argumentos
- `<nome-do-card>`: Nome do card (sem extensão .md), caminho parcial ou caminho absoluto do arquivo do card — caminho é lido direto, sem busca (`guidelines/conduct.md` §Movimentação de cards no board)

## Instruções

1. **Inicializar estado (se necessário):**
   - Tentar ler `.agent_obsidian` no diretório atual (raiz do projeto)
   - Se NÃO existe ou JSON inválido:
     - Executar `python "$OBSIDIAN_VAULT_PATH/scripts/init_agent_state.py"` para criar a estrutura
     - Se falhar, abortar comando
   - Se existe e válido, continuar

2. **Obter vault path:**
   - Ler `.agent_obsidian`
   - Extrair `vault_path` (agora garantido que existe)
   - Usar esse valor para todas as operações

3. **Encontrar o card:**
   - Se o argumento é caminho de card (`guidelines/conduct.md` §Movimentação de cards no board), ler esse arquivo direto — sem busca e sem pedir o nome; a pasta de origem é a pasta de estado do caminho
   - Senão, procurar o card **recursivamente** nas pastas de estado, na ordem:
     `1.not_started/`, `0.backlog/`, `2.in_progress/`, `3.in_review/`
     (`guidelines/conduct.md` §Movimentação de cards no board — a busca por nome
     é recursiva porque cards vivem em subpastas de projeto)
   - Se o card estiver em `0.backlog/`, avisar que ele ainda não foi refinado e
     sugerir rodar `/refine-card` antes de iniciar (não bloquear se o usuário
     insistir)
   - Se não encontrar, listar cards disponíveis

4. **Ler o card:**
   - Ler apenas o necessário para o resumo: frontmatter, `### Descrição` e os títulos das tarefas
   - Ler `guidelines/card work types.md`
   - Se `work_type` estiver ausente, tratar como `implementation`
   - Se `work_type` tiver valor inválido, interromper sem mover o card nem alterar o Git
   - `epic` é válido: move para `2.in_progress` como os tipos sem Git, sem branch
   - Mostrar resumo breve ao usuário
   - **Resolver o projeto do card** (exceto `experiment` e `epic`):
     `python "{vault_path}/scripts/resolve_card_project.py" --card "{card}"` →
     `{repo, name, memory_path, project_path, same_as_cwd}`. Card sem `repo:` cai
     no diretório atual. Erro (repo fora do índice, clones ambíguos): parar antes
     de mover o card ou tocar no Git e mostrar a mensagem do script; clones
     ambíguos → perguntar qual usar e repetir com `--prefer`
   - **Todo comando Git deste comando roda no clone do card:**
     `git -C "{project_path}" …`. Com `same_as_cwd: false`, avisar que o Git será
     feito em `{project_path}`, não no diretório atual

5. **Detectar informações git:**
   - Para `implementation`, obter URL (`git -C "{project_path}" remote get-url origin` ou "Local (sem remote)"), branch atual e branch base do repositório (`main` ou `master`)
     - Verificar qual existe: `git rev-parse --verify main` / `git rev-parse --verify master`
     - Se ambas existirem, preferir `main`
     - Se nenhuma existir, usar a branch atual como base e avisar
   - Para `report` e `investigation`, não exigir repositório Git nem consultar branches; obter a URL do repositório somente se disponível e manter `branch:` vazio
   - Para `experiment` e `epic`, não executar nenhum comando Git e manter `repo:` e `branch:` vazios

6. **Perguntar ao usuário sobre a branch base (antes de criar a branch):**
   - Aplicável somente a `implementation`
   - **A branch do card já existe e já é a atual?** Se `git branch --show-current`
     já é `feature/{slug-do-card}` — caso do `/orchestrate-cards`, que cria a
     worktree e a branch antes de despachar o subagente — **não perguntar nada e
     pular os passos 6, 7 e 8**. Não há usuário para responder dentro de um
     subagente, e a branch já foi criada a partir da base atualizada
   - Se a branch atual **não** é a base (`main`/`master`), perguntar:
     ```
     Você está na branch `{branch-atual}`.
     Deseja mudar para `{base}` antes de criar a branch do card?

     1. Sim — mudar para `{base}` e criar a branch a partir dela (recomendado)
     2. Não — criar a branch a partir de `{branch-atual}`
     ```
   - Se a branch atual **já é** a base, não perguntar — seguir direto
   - **Aguardar a resposta do usuário.** Não assumir a opção 1 nem a 2
   - Se o usuário escolher mudar de branch:
     - Verificar se há alterações não commitadas: `git status --short`
     - Se houver, **parar e avisar** — mudar de branch pode perder trabalho ou
       arrastar alterações para a branch errada. Perguntar o que fazer antes de
       prosseguir (commit, stash ou cancelar)
     - Executar: `git checkout {base}`

7. **Fazer pull da branch base (sempre que este passo rodar):**
   - Aplicável somente a `implementation`, e pulado quando o passo 6 detectou que
     a branch do card já existe
   - Executar: `git pull` na branch base
   - **Sempre rodar**, mesmo que o usuário tenha escolhido continuar na branch
     atual — a branch de trabalho precisa estar atualizada com o remoto antes de
     receber a branch nova
   - Se o pull falhar (conflito, sem upstream, sem remote), **parar e reportar**.
     Não criar a branch sobre um estado desatualizado ou em conflito
   - Se não houver remote configurado, avisar e seguir (não há o que puxar)

8. **Criar branch git:**
   - Aplicável somente a `implementation`
   - Criar nome baseado no card (lowercase, hífens)
   - Executar: `git checkout -b feature/nome-da-branch`

9. **Atualizar frontmatter do card:**
   - Adicionar ou atualizar campos:
     - `repo: {url-do-repo}` para `implementation`, `report` e `investigation`, **só se estiver vazio** — `repo:` já preenchido não é sobrescrito; manter vazio para `experiment` e `epic`
     - `branch: feature/nome-do-card` para `implementation`; manter vazio para os demais tipos
     - Não alterar `work_type`
     - `status: In Progress`
     - `started: {YYYY-MM-DD de hoje}`

10. **Mover o card:**
   - Mover de `{vault_path}/board/{pasta-origem}/card.md`
   - Para `{vault_path}/board/2.in_progress/card.md`
   - `{pasta-origem}` normalmente é `1.not_started`, mas pode ser `0.backlog`
   - Preservar a subpasta de projeto e verificar o resultado:
     `guidelines/conduct.md` §Movimentação de cards no board

11. **Atualizar .agent_obsidian:**
   - Ler arquivo atual
   - Manter todos os campos existentes
   - Atualizar apenas `current_card`:
     ```json
     {
       "name": "nome-do-card",
       "path": "{vault_path}/board/2.in_progress/card.md"
     }
     ```
   - Com `same_as_cwd: false` (card de outro projeto), o `current_card` do
     diretório atual leva também `"project_path": "{project_path}"`, e o
     `.agent_obsidian` do projeto recebe o mesmo `current_card` sem
     `project_path`: criá-lo ou repará-lo antes com
     `python "{vault_path}/scripts/init_agent_state.py" --dir "{project_path}"`
   - Escrever de volta

12. **Confirmar:**
   - Para `implementation`, informar branch base e branch criada como abaixo.
   - Para `report` e `investigation`, omitir as linhas de branch base/branch criada; confirmar que não houve checkout, pull ou criação de branch e informar o destino esperado dos documentos (`docs/{projeto}/reports/` ou `docs/{projeto}/investigations/`).
   - Para `experiment`, omitir dados de repositório e branch; confirmar que nenhum comando Git foi executado e que a pasta atual será usada para criar e manter a ferramenta até limpeza manual.
   - Para `epic`, omitir dados de repositório e branch; confirmar que nenhum comando Git foi executado e que o trabalho é criar e manter os cards filhos e a seção `## Ondas`.
   ```
   ✅ Card iniciado!

   📝 Card: nome-do-card.md
   🔀 Movido: {pasta-origem} → 2.in_progress
   🌿 Branch base: {base} (atualizada com pull)
   🌿 Branch criada: feature/nome-do-card
   📁 Projeto: {project_path} (só quando difere do diretório atual)

   **Resumo da tarefa:**
   [Mostrar breve resumo extraído da descrição e tarefas do card]
   ```
