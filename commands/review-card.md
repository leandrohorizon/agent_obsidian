---
description: Prepara um card de implementation para revisão — revisa o trabalho, commita, faz push, abre o PR e move o card para 3.in_review. Use quando todas as tarefas do card estiverem concluídas.
---

Você é um assistente que gerencia um board Kanban em Obsidian e prepara código para revisão.

## Tarefa
Preparar um card para revisão, movendo-o de "2.in_progress" para "3.in_review" e auxiliando na criação de Pull Request.

## Argumentos
- `<nome-do-card>`: (Opcional) Nome do card (sem extensão .md), caminho parcial ou caminho absoluto do arquivo do card — caminho é lido direto, sem busca (`guidelines/conduct.md` §Movimentação de cards no board). Se não fornecido, usa o card do `.agent_obsidian`

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida

2. **Determinar qual card revisar:**
   - Se `<nome-do-card>` foi fornecido como argumento, usar ele: caminho de card é lido direto (passo 3); nome é buscado
   - Sem argumento **no vault** (diretório atual = `vault_path`): pedir ao usuário o card, sem ler o `.agent_obsidian` (`guidelines/conduct.md` §Sessões paralelas)
   - Sem argumento **fora do vault**:
     - Tentar ler `.agent_obsidian` no diretório atual
     - Se arquivo existe e tem `current_card` não-null, usar `current_card.path` diretamente (não precisa buscar!)
     - Se não existe ou `current_card` é null, pedir ao usuário o nome do card

3. **Ler e validar o card:**
   - Se veio do `.agent_obsidian`, usar o path direto: ler `current_card.path`
   - Se o argumento é caminho de card (`guidelines/conduct.md` §Movimentação de cards no board), ler esse arquivo direto — sem busca e sem pedir o nome
   - Se foi passado nome, procurar **recursivamente** em
     `$OBSIDIAN_VAULT_PATH/board/2.in_progress/` e, se não achar, nas demais
     pastas de estado (`guidelines/conduct.md` §Movimentação de cards no board)
   - Ler o card pela **leitura enxuta** (`guidelines/IA best practices.md` §6)
   - Ler `guidelines/card work types.md`
   - Diretrizes deste comando: `conduct.md`, `IA best practices.md` e
     `card work types.md`; `commit guidelines.md` é lida no passo 5b e
     `code guidelines.md` só se houver código a corrigir
     (`guidelines/conduct.md` §"Carregamento de `guidelines/` — seletivo")
   - Card sem `work_type` é `implementation`; valor desconhecido interrompe o fluxo com erro explícito
   - Para `report`, `investigation`, `experiment` e `epic`, não criar commit/push/PR nem mover para `3.in_review`; informar que esses tipos vão diretamente para `/complete-card`
   - Para `experiment` e `epic`, não executar nenhum comando Git
   - Só após confirmar `implementation`, resolver o projeto do card
     (`python "{vault}/scripts/resolve_card_project.py" --card "{card}"`; erro
     interrompe o fluxo, e card sem `repo:` (código 3) pergunta o repositório — `guidelines/conduct.md` §"Carregamento de contexto do card") e verificar o repositório Git de `{project_path}` e se há
     alterações para revisar. Com `same_as_cwd: false`, todo comando Git e `gh`
     deste comando roda nesse clone (`git -C "{project_path}"`, `gh` com
     `--repo` ou a partir de `{project_path}`) — `guidelines/conduct.md`
     §Card de outro projeto
   - `unpublished: true` → **recusar** sem commit, envio, PR nem mover o card:
     o repositório ainda não foi publicado e a revisão fica para a publicação
     (`guidelines/conduct.md` §Repositório ainda não publicado). Mostrar ao
     usuário como publicar
   - Verificar se todas as tarefas `- [ ]` foram completadas `- [x]` — as tarefas
     concluídas são leitura sob demanda, então lê-las aqui é o caso de uso previsto.
     A seção `### Verificação Pós-Deploy` não entra nesta checagem de tarefas: ela é executada
     pelo `/complete-card` e pode falhar sem que o card deixe de estar concluído.
     Mas confira que foi **avaliada** (tabela preenchida ou linha `**Não se aplica:**`):
     seção vazia em `implementation` → avisar e avaliá-la pelos dois testes de
     `guidelines/IA best practices.md` §7 antes de abrir o PR
   - Se houver tarefas pendentes, avisar o usuário (o `/complete-card` não exige todas em `[x]` com o PR mergeado: o que faltar vira card de continuação — mas é melhor fechar antes do PR)

4. **Revisar o trabalho:**
   - Verificar se a seção "### Descrição Técnica do que Foi Feito" está preenchida
   - Verificar se a seção "### Conhecimento Adquirido pela IA" está preenchida
   - Se faltar documentação, pedir ao usuário para completar ou completar automaticamente

5. **Preparar commit/PR:**

   a) **Status do Git:**
      - Executar `git status` para ver alterações
      - Executar `git diff` para revisar mudanças; se o diff for extenso, ler por
        arquivo (`git diff -- {arquivo}`) em vez do diff inteiro

   b) **Ler o histórico como quem acabou de entrar:**
      - Ler `guidelines/commit guidelines.md` — carregamento sob demanda deste
        passo, que escreve e verifica histórico
      - Executar `git log <base>..HEAD --stat`, com `<base>` na branch base do
        PR (passo 5e, Passo 1: a branch anterior quando empilhada, senão a
        default), e ler a sequência de commits
      - Aplicar o critério de verificação de `guidelines/commit guidelines.md`
      - Se o histórico reprovar, apontar os commits e **propor** a reorganização;
        executar só com autorização explícita do usuário (`guidelines/conduct.md`)

   c) **Criar commit (se necessário):**
      - Se houver alterações não commitadas, sugerir commit
      - Usar descrição do card para criar mensagem de commit clara
      - Seguir `guidelines/commit guidelines.md`
      - Perguntar ao usuário se quer commitar automaticamente

   d) **Push da branch:**
      - Verificar se a branch foi enviada: `git branch -r`
      - Se não, sugerir: `git push -u origin <branch-name>`

   e) **Criar Pull Request com descrição inteligente:**

      **Passo 1: Detectar branch base**
      - Branch empilhada — o `/orchestrate-cards` informou a branch anterior, ou
        o usuário pediu para empilhar → a base é essa branch (`--base
        feature/{anterior}`), e o corpo do PR diz sobre qual PR está empilhado
        e o que fazer depois do merge dele
      - Senão, a base é a branch default do repositório (`main` ou `master`)
      - Se não estiver clara, tentar em ordem: `origin/main`, `origin/develop`

      **Passo 2: Detectar template de PR**
      - Procurar em ordem:
        1. `.github/PULL_REQUEST_TEMPLATE.md`
        2. `.github/pull_request_template.md`
        3. `.github/PULL_REQUEST_TEMPLATE/*.md`
      - Se múltiplos templates: escolher mais relevante baseado no trabalho (feat, fix, etc.)

      **Passo 3: Gerar descrição**
      - **Fontes, com peso igual:**
        - **O card** — "Descrição Técnica do que Foi Feito", "Discussões" (leitura
          sob demanda) e "Conhecimento Adquirido". É onde está o *porquê* das decisões
        - **Os commits** — `git log <base>..HEAD --oneline` para conferir o que
          entrou e não deixar nada de fora
      - **Se template existe:** manter a estrutura do template e substituir TODOS
        os placeholders (TODO, `<!-- comentários -->`, seções vazias)
      - **Se NÃO existe template:** usar a estrutura padrão abaixo como fallback
        ```markdown
        ## 🧾 Resumo
        [Resumo geral das mudanças em 2-3 linhas]

        ## 🔧 O que foi feito
        - [Agrupamento inteligente dos commits]
        - [Destacar impacto técnico e de negócio]

        ## 🧪 Como testar
        [Passos sugeridos baseados nas mudanças]

        ## ⚠️ Observações
        [Riscos, dependências, notas importantes se houver]
        ```
      - **Regras:** output em pt-BR; não copiar mensagens de commit — interpretar
        e agrupar; focar em impacto técnico e de negócio; destacar riscos

      **Passo 4: Criar PR**
      - Executar: `gh pr create --title "Título" --body "$(cat <<'EOF' ... EOF)"`
        passando a descrição diretamente via `--body` (heredoc), **sem criar
        arquivo temporário**
      - **Nunca** usar `--body-file` com arquivo temporário (`/tmp/...`) — a
        descrição vai inline no comando
      - Capturar número e URL do PR

6. **Atualizar o card:**

   a) **Coletar informações do repositório:**
      - Executar `git remote get-url origin` para obter URL do repo
      - Executar `git branch --show-current` para obter branch atual
      - Capturar número e URL do PR criado

   b) **Atualizar frontmatter YAML:**
      - Se frontmatter NÃO existe, criar no início do arquivo:
        ```yaml
        ---
        repo: {git remote URL no formato git@github.com:org/repo.git}
        branch: {branch atual}
        status: In Review
        started: {YYYY-MM-DD se existir, senão data de hoje}
        reviewed: {YYYY-MM-DD de hoje}
        pr_url: {URL do PR}
        ---
        ```

      - Se frontmatter JÁ EXISTE, atualizar apenas campos necessários:
        - `status: In Review`
        - `reviewed: {YYYY-MM-DD de hoje}`
        - `pr_url: {URL do PR}`
        - Adicionar `repo:` e `branch:` se não existirem
        - Preservar todos os outros campos existentes

7. **Mover o card:**
   - Mover arquivo de `$OBSIDIAN_VAULT_PATH/board/2.in_progress/card.md`
   - Para: `$OBSIDIAN_VAULT_PATH/board/3.in_review/card.md`
   - Preservar a subpasta de projeto e verificar o resultado:
     `guidelines/conduct.md` §Movimentação de cards no board

8. **Limpar a worktree (modo orquestrado):**
   - Aplicável somente quando o trabalho rodou em `git worktree`, preparada pelo
     `/orchestrate-cards`. Identificação: no diretório atual, `.git` é um
     **arquivo** e não um diretório (`git rev-parse --git-dir` ≠ `.git`). Em
     trabalho normal fora do lote, o diretório atual é o repositório e este passo
     não roda
   - Remover `<worktree>/.agent_obsidian`, criado pelo `/start-card` dentro da
     worktree: é untracked e impede a remoção limpa
   - Executar, **do repositório principal** (o caminho vem no prompt do
     subagente ou, sem subagente, do passo 8 do `/orchestrate-cards`):
     `git -C {repo-principal} worktree remove {worktree}`
     - Recusa por arquivo não commitado → **não forçar** com `--force`: reportar
       o que sobrou e deixar a decisão com o usuário (`guidelines/conduct.md`)
   - A branch `feature/{nome-do-card}` **não** é apagada aqui: o `/complete-card`
     roda depois, no repositório principal, e é ele quem apaga após o merge

9. **Confirmar:**
   ```
   ✅ Card movido para revisão!

   📝 Card: nome-do-card.md
   🔀 Movido: 2.in_progress → 3.in_review
   🔗 PR: #123 - url-do-pr
   📦 Branch: feature/nome-do-card
   📂 Repo: org/repo

   Frontmatter atualizado:
   - status: In Review
   - reviewed: YYYY-MM-DD
   - pr_url: https://github.com/org/repo/pull/123

   Próximos passos:
   - Aguardar revisão da equipe
   - Fazer ajustes se necessário
   - Use /complete-card quando o PR for aprovado e merged
   ```

## Notas Importantes
- Certifique-se de que todo o trabalho está documentado no card
- Não force push em branches já enviadas
- Se houver conflitos, resolva antes de criar PR
