---
description: Carrega o contexto de um card — card, diretrizes, memórias, dependências e estado Git — ou do projeto quando não há card, delegando a leitura ao /load-context-read. Use ao abrir uma sessão para retomar trabalho em andamento.
---

Você é um assistente que carrega o contexto completo de um card — ou do projeto, quando ainda não há card — para iniciar ou continuar uma sessão de trabalho.

## Tarefa
Carregar todo o contexto necessário. **Com card:** o próprio card, guidelines (conduta + código), condensed memory e cards dependentes, preparando o ambiente para trabalhar na tarefa. **Sem card:** guidelines, memória do projeto, estado do Git e os cards deste repositório, sem pedir nome de card e sem tocar no `.agent_obsidian`.

## Argumentos
- `<nome-do-card>`: (Opcional) Nome do card (sem extensão .md), caminho parcial ou caminho absoluto do arquivo do card — caminho é lido direto, sem busca (`guidelines/conduct.md` §Movimentação de cards no board). Se não fornecido, usa o card do `.agent_obsidian`; se o estado não tiver card, o comando roda no **modo sem card**

## Leitura em subagente barato

Quem lê não é quem raciocina (`guidelines/IA best practices.md` §1.2): a leitura
— card, diretrizes, memórias, cards relacionados, Git e diff da branch do card —
roda em `/load-context-read`, um comando com `context: fork` e `model: haiku`, e
só o resumo fixo dele entra nesta sessão. Este comando fica na sessão principal
porque pergunta ao usuário e tem efeito colateral (checkout, pull,
`.agent_obsidian`).

## Modos
- **Com card:** há `<nome-do-card>` ou `.agent_obsidian` com `current_card` preenchido. Segue os passos 1 a 5.
- **Sem card:** nenhum argumento e `current_card` ausente, `null` ou estado ilegível. Segue a seção "Modo sem card" e **não** pede nome de card.

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida
   - Se não estiver, instruir: `export OBSIDIAN_VAULT_PATH="/caminho/para/vault"`

2. **Delegar a leitura:**
   - Executar `/load-context-read {argumento}` — o mesmo argumento recebido, ou
     nenhum. O comando decide o modo (card ou projeto), lê tudo e devolve o
     resumo do formato fixo definido em `commands/load-context-read.md`.
   - **Não reler** card, diretrizes nem memórias nesta sessão: os passos
     seguintes usam só o resumo. Releitura anula o ganho da delegação.
   - Onde `context: fork` não existe (Gemini, skills do VS Code), o comando de
     leitura roda inline e devolve o mesmo resumo — sem economia, sem perda.

3. **Tratar o resumo:**
   - `erros:` preenchido (card não encontrado, `work_type` inválido, vault não
     configurado) → apresentar o erro e parar, **sem efeito colateral**.
   - `erros:` com `código 3` (card sem `repo:`) → perguntar o repositório
     (`guidelines/conduct.md` §"Carregamento de contexto do card") e rodar o
     `/load-context-read` de novo.
   - `modo: projeto` → seguir "Modo sem card".
   - `modo: card` → seguir os passos 4 e 5 com `work_type`, `branch:` e `path`
     do resumo.

4. **Sincronizar branch e estado (`.agent_obsidian`):**
   - Aplicável somente a `implementation`; para `report`, `investigation`, `experiment` e `epic`, não comparar branch, perguntar sobre checkout, executar comandos Git ou afirmar que a branch está sincronizada
   - Atualizar `.agent_obsidian.current_card` para o card carregado, preservando todos os outros campos, também para `report`, `investigation` e `experiment`
   - `projeto:` do resumo com `same_as_cwd: false`: seguir
     `guidelines/conduct.md` §Card de outro projeto — o Git deste passo roda com
     `git -C "{project_path}"`; o estado continua só no `.agent_obsidian` do diretório atual
   - Comparar a branch atual (`git:` do resumo) com a branch do card (`branch:`
     do resumo)
   - **Se divergirem**, o card está ativo mas o repositório está em outra branch.
     Perguntar ao usuário antes de trocar:
     ```
     O card está na branch `{branch-do-card}`, mas o repositório está em `{branch-atual}`.
     Deseja mudar para `{branch-do-card}`?

       1. Sim — trocar de branch (recomendado)
       2. Não — continuar em `{branch-atual}`
     ```
     - **Aguardar a resposta.** Não trocar de branch sem confirmação.
     - Se o usuário escolher trocar, verificar alterações não commitadas com
       `git status --short`. Se houver, parar e perguntar o que fazer (commit,
       stash ou cancelar); caso contrário, executar
       `git checkout {branch-do-card}`.
     - Atualizar a branch com o remoto: executar `git pull` na branch do card.
       Se falhar (conflito, sem upstream ou sem remote), parar e reportar; não
       seguir com contexto de uma branch desatualizada ou em conflito. Se não
       houver remote configurado, avisar e seguir (não há o que puxar). No
       repositório ainda não publicado (`unpublished: true` em
       `projeto:` do resumo), não fazer pull: avisar e seguir
       (`guidelines/conduct.md` §Repositório ainda não publicado).
   - Atualizar `.agent_obsidian.current_card` com `name` e `path` do resumo — o
     `path` já é a localização real, inclusive de card movido. Preservar os
     outros campos (`version`, `vault_path`, `guidelines_path`,
     `condensed_memory_path`).
   - Se a branch já é a do card e `current_card` já está correto, não alterar
     nada — apenas reportar que está sincronizado.
   - O diff da branch (`branch_do_card:` do resumo) foi calculado contra a branch
     do card, então continua válido depois do checkout.

5. **Apresentar resumo do contexto:**
   - Para `report` e `investigation`, substituir os campos Branch/Pull por `Git: não aplicável a este tipo` e omitir as seções de contexto/modificações da branch.
   - Para `experiment`, informar `Git: não utilizado conforme o tipo do card` e omitir qualquer seção de branch, pull ou diff.
   ```
   📋 Contexto carregado: {nome-do-card}

   **Estado:** {Not Started|In Progress|In Review|Done}
   **Localização:** board/{pasta}/
   **Branch:** {branch-atual} {✅ sincronizada com o card | ⚠️ divergente (card: {branch-do-card})}
   **Pull:** {✅ atualizada com o remoto | ⚠️ falhou: {motivo} | — sem remote | — não publicado}
   **Estado (.agent_obsidian):** {✅ atualizado | ✅ já estava correto}

   ## Resumo da Tarefa
   {Descrição do card em 2-3 linhas}

   ## Tarefas Pendentes
   - [ ] Tarefa 1
   - [ ] Tarefa 2
   {listar apenas as não completadas}

   ## Dependências
   {Se houver, listar cards dos quais este depende, com resumo}
   {Se não houver: "Nenhuma dependência identificada"}

   ## Dependentes
   {Se houver, listar cards que dependem deste, com o que consomem}
   {Se não houver: "Nenhum card depende deste"}

   ## Discussões Recentes
   {Últimas 1-2 discussões registradas}
   {Se não houver: "Nenhuma discussão registrada ainda"}

   ## Contexto do Repositório
   🌿 Branch: {branch-name}
   📝 Alterações: {número de arquivos modificados}
   💾 Último commit: {hash} {mensagem}

   ## Modificações da Branch (relacionadas ao card)

   ### Commits na branch ({n} commits)
   - {hash} {mensagem}
   - {hash} {mensagem}

   ### Arquivos Modificados (Commitados)
   - {status} {arquivo} (+{linhas} -{linhas})
   - {status} {arquivo} (+{linhas} -{linhas})
   {Se nenhum: "Nenhum arquivo commitado relacionado"}

   ### Arquivos Modificados (Não Commitados)
   **Staged:**
   - {status} {arquivo} (+{linhas} -{linhas})
   {Se nenhum: "Nenhum arquivo staged"}

   **Unstaged:**
   - {status} {arquivo} (+{linhas} -{linhas})
   {Se nenhum: "Nenhum arquivo unstaged"}

   {Se houver arquivos excluídos da análise}
   ⚠️ Arquivos não relacionados excluídos: {lista resumida}

   ## Guidelines Carregadas
   ✅ {n} arquivos, {KB} KB: {lista}  (lidas pelo /load-context-read)
   ℹ️ `code guidelines.md` e `commit guidelines.md` não entram: nenhuma etapa deste comando escreve código ou histórico

   ## Conhecimento Consolidado
   ✅ Memória de projeto carregada: condensed memory/projects/{projeto}.md ({n} categorias)
   ✅ Memória de feature carregada: condensed memory/features/{feature}.md ({n} categorias)
   {Se o card não tem feature: ou o arquivo não existe}
   ⚠️ Memória de feature não carregada (card sem feature: ou arquivo inexistente)
   {Se não há memória de projeto}
   ⚠️ Nenhum conhecimento consolidado ainda

   📥 Contexto: {linha 📥 do resumo}

   ---

   ✅ Contexto completo carregado!

   Estou pronto para trabalhar neste card. As guidelines (conduta + código) e o
   conhecimento acumulado de tarefas anteriores estão disponíveis para consulta.

   Próximos passos sugeridos:
   - Use /work-on-card "{nome}" para começar/continuar trabalhando
   - Consulte as discussões anteriores para contexto de decisões
   ```

## Modo sem card

Vale quando não há argumento e o `.agent_obsidian` não tem `current_card` (ou não
existe, ou é ilegível) — o `/load-context-read` devolve `modo: projeto`. Responde
"onde este repositório está" sem exigir um card — o caso mais comum de início de
sessão.

**Este modo é somente leitura.** Não pede nome de card, não cria nem regrava o
`.agent_obsidian` e não escreve no repositório: nada de `git checkout`,
`git pull` ou `git fetch`.

### O que é o contexto de projeto

Diretrizes da etapa, memória de projeto, estado do Git (com upstream e à
frente/atrás) e os cards deste repositório em `2.in_progress/` e `3.in_review/`,
comparando o `repo:` de cada card com o remote normalizado para `owner/repo` —
leitura feita pelo `/load-context-read`.

**Fora do contexto de projeto, com motivo:**

- `condensed memory/features/{feature}.md` — o path depende do `feature:` do card;
  sem card não há feature, e carregar todas as features seria ruído.
- `condensed memory/operational/*.md` — `guidelines/conduct.md` reserva a memória
  operacional ao `/work-on-card`, o único comando que a carrega.
- Cards em `0.backlog/`, `1.not_started/` e `4.done/` — são fila e histórico, não
  o estado ativo do repositório; a visão completa é do `/board-status`.
- Cards dependentes e dependentes deste — a relação parte de um card.
- Diff da branch atual contra a base — sem card o diff não é atribuível a nenhum
  trabalho e não muda a próxima ação.

### S1. Não alterar o estado

O `.agent_obsidian` sai **intocado** neste modo: não criar, não gravar
`current_card`, não corrigir `path` de card movido e não reescrever `version`,
`guidelines_path` ou `condensed_memory_path`. Se o arquivo existir, só leitura.
Não executar `scripts/init_agent_state.py` nem `validate_agent_state()`, que
delega a ele: os dois escrevem no `.agent_obsidian`.

### S2. Sincronizar branch e `git pull`: não

- Sem card o comando **não troca de branch e não faz `git pull`**. Não existe
  branch de card para sincronizar; puxar a branch atual altera a working tree sem
  que o usuário tenha escolhido o alvo e pode arrastar trabalho de outro card.
- O comando só **reporta**: branch atual, upstream e se está à frente/atrás. Quem
  decide atualizar é o usuário — sugerir `git pull` ou `git switch` no resumo,
  sem executar.
- A branch atual pode ser a default, uma branch de card já mergeado ou qualquer
  outra; o comando não julga nem corrige.

### S3. Apresentar o resumo do projeto

```
📦 Contexto do projeto: {projeto}
ℹ️ Modo sem card — `.agent_obsidian` não foi alterado.

## Guidelines Carregadas
✅ {n} arquivos, {KB} KB: {lista}

## Conhecimento Consolidado
✅ Memória de projeto carregada: condensed memory/projects/{projeto}.md ({n} categorias)
⚠️ Nenhum conhecimento consolidado ainda

## Contexto do Repositório
🌿 Branch: {branch} — {↑{n} ↓{n} vs {upstream} | sem upstream}
📝 Alterações: {n} arquivos modificados
💾 Último commit: {hash} {mensagem}

## Cards deste Repositório
### 🚧 In Progress ({n})
- {nome} — branch: {branch} | work_type: {work_type}
### 👀 In Review ({n})
- {nome} — PR: {pr_url}
{Se nenhum: "Nenhum card deste repositório em 2.in_progress ou 3.in_review"}

ℹ️ Memória de feature e memória operacional ficam fora do contexto de projeto
   (dependem do card). O uso do Git foi apenas leitura.

Próximos passos sugeridos:
- Use /load-context "{nome}" para carregar um card inteiro
- Use /board-status para o board completo
- Use /start-card "{nome}" para iniciar um card
```

## Casos de Uso

### Iniciar nova sessão de trabalho
```
/load-context "implementar autenticação"
```
Carrega todo o contexto do card antes de começar a trabalhar.

### Retomar trabalho após interrupção
```
/load-context "refatoração api"
```
Recarrega contexto incluindo discussões e progresso anterior.

### Revisar card antes de review
```
/load-context "feature payments"
```
Carrega contexto completo para preparar PR ou revisão.

### Retomar card em outra branch
```
/load-context
```
Se o repositório estiver em uma branch diferente da do card, o comando pergunta se
deve trocar para a branch correta e atualiza o `.agent_obsidian`.

### Sessão nova, sem card ativo
```
/load-context
```
Sem argumento e com `current_card: null` no `.agent_obsidian`, o comando **não pede
nome de card**: carrega o `guidelines/` inteiro e a memória do projeto, mostra o
estado do Git e lista os cards deste repositório em `2.in_progress` e
`3.in_review`. Não troca de branch, não faz `git pull` e deixa o `.agent_obsidian`
intocado. Este caso só vale para a ausência de card — com argumento, ou com card
ativo no estado, o comportamento é o dos passos 1 a 5.

## Notas Importantes
- Este comando **não altera o conteúdo do card** — é de leitura para contexto
- No modo sem card o comando também **não escreve no repositório**: nenhum
  `git checkout`, `git pull` ou `git fetch`, e o `.agent_obsidian` sai intocado
- A sincronização (passo 4) e a análise da branch do card rodam só para
  `implementation`; `report`, `investigation`, `experiment`, `epic` e `work_type`
  desconhecido pulam as duas
- A leitura roda em `/load-context-read`; esta sessão recebe só o resumo

### Análise de Modificações da Branch
Feita pelo `/load-context-read`, contra a branch do card.
- O comando analisa TODAS as modificações na branch (commitadas e não commitadas)
- Filtra automaticamente para mostrar apenas arquivos relacionados ao card
- Arquivos excluídos automaticamente:
  - `.obsidian/**` (configurações do Obsidian)
  - `board/**/*.md` (outros cards do board)
  - Arquivos de configuração genéricos não mencionados no card
- Para inferir relação, o comando verifica:
  - Menções explícitas no card (nome de arquivo, diretório, componente)
  - Palavras-chave do título/descrição do card nos caminhos dos arquivos
  - Padrões de extensão relevantes ao tipo de tarefa
- Se em dúvida, o comando prefere INCLUIR o arquivo (melhor excesso que falta de contexto)
