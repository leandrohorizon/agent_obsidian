---
description: Executa cards de implementation em lote, um subagente por card em git worktree própria, com PRs em draft (ou só commits locais em repositório ainda não publicado); com um épico, roda uma onda de cada vez, esperando o merge ou empilhando sobre a onda anterior. Use para despachar vários cards prontos de 1.not_started ou as ondas de um épico.
---

Você é um orquestrador que coordena subagentes para trabalhar nos cards do board em lotes isolados — um subagente por card, cada um na sua própria `git worktree`.

## Tarefa
Executar cards de implementação em lote. Com um **épico** indicado, executar **uma onda de cada vez**, na ordem que o épico declara. Sem épico, executar todos os cards de implementação de `1.not_started/` numa onda só, como antes. Em ambos os casos os PRs são abertos **em draft** — exceto em repositório ainda não publicado (`guidelines/conduct.md` §Repositório ainda não publicado), onde nada sai do computador. No épico, o usuário escolhe se cada onda espera o merge da anterior ou **empilha** sobre ela.

## Argumentos
- `[épico ou filtro]`:
  - Nome, caminho parcial ou caminho absoluto do arquivo de um card com `work_type: epic` → **modo épico**: executa as ondas daquele épico.
  - Qualquer outro valor → **modo lote**: processa os cards de implementação de `1.not_started/`, usando o valor como filtro de nome.
  - Omitido → **modo lote** sem filtro.

## Dois modos

| | Modo épico | Modo lote |
| --- | --- | --- |
| Escopo | só os cards citados nas ondas do épico | todos os `implementation` de `1.not_started/` |
| Ordem | uma onda por execução, confirmada a cada vez | uma onda só |
| Cards fora do escopo | ignorados e listados no relatório | — |

Comum aos dois: o épico **não é executado** (ele é a fonte da ordem), um subagente por card, uma `git worktree` por card, e a confirmação do usuário como autorização de commit, push e PR em draft.

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida
   - Ler `guidelines/card work types.md` para selecionar somente implementações
   - Ler `.agent_obsidian` (criar/validar via `validate_agent_state()` se necessário)
   - Se `current_card` não for null, **avisar** que já existe um card ativo neste
     projeto e perguntar se o usuário quer continuar mesmo assim (o orquestrador
     trabalha em vários cards; um card ativo pode indicar trabalho em andamento)

2. **Resolver o argumento e listar o board:**
   - Listar os cards de cada pasta de estado com `list_board_cards`
     (`commands/lib/common.sh`). A listagem é **recursiva** de propósito: os cards
     vivem em subpastas de projeto e uma listagem só da raiz devolve zero cards
   - Se `[épico ou filtro]` é caminho de card (`guidelines/conduct.md` §Movimentação de cards no board),
     usar esse arquivo direto, sem casar nome
   - Senão, se `[épico ou filtro]` foi fornecido, casar contra o basename sem `.md`:
     primeiro exato, depois parcial e case-insensitive. Vários cards casando →
     **perguntar qual**, nunca escolher sozinho. Nenhum casando → informar e
     encerrar
   - Ler `work_type` do card casado com `parse_frontmatter`
   - Casou com `epic` → **modo épico** (passo 3). Qualquer outro tipo, ou nenhum
     argumento → **modo lote** (passo 4), com o valor como filtro quando houver

3. **Modo épico — montar as ondas e os grupos de PR:**
   - Ler **só** a seção de ondas do épico (`guidelines/IA best practices.md` §6):
     da linha `## Ondas` até o próximo heading `## `. Formato em
     `templates/card/epic.md`. Dentro da região:
     - cada `### Onda {N}` abre uma onda
     - cada `**PR {nome}**` abre um **grupo**: os cards abaixo dele viram um PR
       só, executados em sequência no mesmo worktree
     - card sem bloco `**PR …**` acima é um grupo de um card — um PR por card
     - `**Colisão aceita:**` dentro da onda lista, entre backticks, os arquivos
       que o usuário aceitou disputar em paralelo naquela onda
     - `**Empilhar:** sim|não`, antes da primeira onda, é a escolha de empilhar
       (passo 7); ausente → perguntar
     - só `- [[card]]` conta como card; prosa, linha de blockquote (`>`) e bloco
       cercado por ``` são ignorados
     - a **ordem é a ordem de aparição**; número fora de sequência é divergência
   - **Fallback:** seção ausente, ou sem nenhum `- [[card]]` em nenhuma onda →
     derivar dos filhos:
     - conjunto = `parse_frontmatter_list "$épico" "dependents"`
     - onda(card) = 1 + maior onda entre as dependências **dentro do conjunto**,
       ignorando o link para o épico — parentesco não é dependência de execução
       (`guidelines/IA best practices.md` §8)
     - um grupo por card
     - ciclo, ou dependência apontando para fora do conjunto → divergência
   - **Validar antes de executar:**
     - cada wikilink resolve para exatamente um card do board, em `1.not_started`,
       `2.in_progress`, `3.in_review` ou `4.done` — card em `0.backlog` ou
       `5.archived` é divergência
     - todo card das ondas tem `work_type: implementation`
     - a mão autoritativa é o `dependents` do épico: o conjunto das ondas precisa
       ser **igual** a ele. Filho fora das ondas e card em onda que não é filho
       são divergências
     - `depends_on` do filho apontando para o épico é opcional: quando existe, é
       parentesco e não conta como dependência de execução
     - nenhum card em duas ondas nem em dois grupos
     - nenhuma dependência interna na **mesma** onda (rodaria em paralelo) nem em
       onda **posterior** (inverteria a ordem)
   - **Divergência aborta:** imprimir card, onda/grupo e regra violada, e encerrar
     sem pedir confirmação, sem criar worktree e sem commitar. Não reagrupar, não
     corrigir o épico e não seguir com o plano parcial — plano quebrado não tem
     como executar
   - **Colisão de arquivo não é divergência:** é decisão do usuário, tomada no
     passo 7 (`guidelines/IA best practices.md` §"Sobreposição de arquivo entre
     cards")

4. **Modo lote — montar a lista:**
   - Candidatos: todos os cards de `1.not_started/`, recursivo; aplicar o filtro
     de nome quando houver
   - Ler `work_type` de cada candidato; ausente significa `implementation`
   - Processar apenas `implementation`; excluir `report`, `investigation`,
     `experiment` e `epic` e informar quais foram ignorados
   - Reportar tipos desconhecidos como inválidos e não processá-los
   - Se não houver cards de implementação elegíveis, informar os ignorados e
     encerrar sem exigir repositório Git
   - Uma onda só, com todos os elegíveis
   - Todos rodariam em paralelo: a colisão de arquivo entre eles é verificada e
     perguntada no passo 7, igual ao modo épico

5. **Resolver o diretório de cada card:**
   - O clone de cada card vem do índice de projetos
     (`condensed memory/README.md` §Índice de projetos):
     `python "{vault}/scripts/resolve_card_project.py" --card "{card}"` →
     `project_path`, que é o `{repo}` dos passos seguintes, e `unpublished`
   - `unpublished: true` → repositório ainda não publicado
     (`guidelines/conduct.md` §Repositório ainda não publicado): os passos 6 a 11
     seguem o **modo local** nesse repositório. Repositórios publicados e não
     publicados podem conviver no mesmo épico; o modo é por repositório
   - Card com `repo:` vazio → **bloqueado**: o repositório ainda não existe e não
     há onde criar a worktree (o script sai com código 3). Sem pergunta no lote:
     o card fica fora da onda e entra no relatório
   - Erro do script → **bloqueado**, com a mensagem: repo fora do índice (clone
     local não encontrado ou índice desatualizado — `index_projects.py`) ou
     clones ambíguos (perguntar qual usar e repetir com `--prefer`)
   - **Todos os cards de um grupo precisam resolver para o mesmo repositório.**
     Grupo com cards de repositórios diferentes é divergência — um PR não
     atravessa repositório. Reportar e encerrar sem executar
   - Nunca usar o diretório atual para um card de outro repositório: commitar no
     repositório errado é pior do que bloquear

6. **Decidir o empilhamento e escolher a onda:**
   - **Empilhar, por repositório** (só modo épico):
     - repositório não publicado → **sempre empilha**, sem perguntar: não há
       merge até a publicação
     - repositório publicado → vale o `**Empilhar:**` de `## Ondas`. Linha
       ausente → perguntar uma vez, antes de classificar a onda:
       ```
       Como as ondas do épico "{nome}" seguem?

          1. Esperar o merge — cada onda nasce da branch default, depois do
             merge da anterior
          2. Empilhar — cada onda nasce da branch do card anterior do mesmo
             repositório; o PR em draft aponta para essa branch e o merge segue
             a ordem da pilha
       ```
       Gravar `**Empilhar:** sim|não` em `## Ondas`, antes da primeira onda
       (formato em `templates/card/epic.md`), e registrar em "Discussões" do
       épico a escolha e a data. Não perguntar de novo nas execuções seguintes
     - Modo lote não empilha: cada grupo nasce da branch default (a local, no
       repositório não publicado)
   - **Card assentado:** em `4.done`, ou em `3.in_review` num repositório que
     empilha — já está na pilha e é base para os seguintes
   - Modo épico: a **primeira** onda com algum card não assentado
   - Modo lote: a lista do passo 4, com um grupo por card
   - Classificar cada card da onda pela pasta em que está no board:
     - `4.done` → já concluído, sai do grupo
     - `1.not_started` → pronto para executar
     - `3.in_review` num repositório que empilha → já está na pilha, sai do grupo
     - `3.in_review` num repositório que não empilha → **parar**: há PR em
       draft esperando merge, e a onda seguinte depende desse código na base.
       Pedir merge e `/complete-card` do card antes de continuar
     - `2.in_progress` → **parar**: card já iniciado fora do lote. Pedir
       `/review-card` (ou `/complete-card`) dele antes de continuar
   - **Base da pilha**, para cada repositório que empilha: o `branch:` do card
     em `3.in_review` desse repositório que aparece **por último** em `## Ondas`.
     Nenhum card desse repositório em revisão → branch default. Os repositórios
     alternam entre ondas, então a base é sempre a do **mesmo** repositório,
     mesmo que a onda anterior seja de outro
   - **Duas bases possíveis param a onda:** se a última onda com cards em
     revisão de um repositório tiver **dois ou mais grupos** dele, empilhar
     sobre um perderia o código do outro. Parar e pedir ao usuário que junte as
     branches (ou faça o merge, no repositório publicado) antes de continuar
   - Grupo cujos cards estão todos em `4.done` → sai da onda. Onda sem nenhum
     grupo restante → avançar para a próxima; todas as ondas concluídas →
     informar que o épico está pronto para `/complete-card`
   - Qualquer card bloqueado (passo 5) → o **grupo** não roda: informar o motivo
     e encerrar. Resolver o bloqueio é decisão do usuário

7. **Resolver colisões de arquivo e apresentar o plano:**
   - **Detectar** sobre os grupos que vão rodar nesta onda (passo 6), nos dois
     modos (`guidelines/IA best practices.md` §"Sobreposição de arquivo entre
     cards"): juntar os arquivos que cada card toca — `## Arquivos` do card
     quando existir, senão inferido do texto — mais os de estrutura
     compartilhada (`__init__.py` que registra blueprint, `schema.sql`,
     `Makefile`, `requirements.txt`, `conftest.py`). Colisão = dois grupos da
     mesma onda, no mesmo repositório, tocando o mesmo arquivo. Arquivo listado
     em `**Colisão aceita:**` daquela onda não conta
   - **Perguntar, uma vez por conjunto de grupos que se ligam por arquivo
     disputado.** Nunca resolver sozinho:
     ```
     ⚠️ Colisão na onda {N}: {grupo-a} e {grupo-b} tocam {arquivos}
     ({declarado em ## Arquivos | inferido do texto}).
     Em paralelo, o segundo PR a entrar terá conflito no merge.

        1. Juntar no mesmo PR — cards em sequência na mesma branch (recomendado)
        2. Adiar {grupo-b} — {modo épico: vai para a onda {N+1} | modo lote: fica fora desta execução}
        3. Rodar em paralelo e aceitar o conflito no merge
        4. Cancelar a orquestração
     ```
   - **Aplicar a resposta:**
     - Modo épico: reescrever `## Ondas` do épico — juntar os grupos num
       `**PR {nome}**` (ordem de aparição), mover as linhas do grupo adiado para
       a onda seguinte (criando `### Onda {N+1}` se não existir) ou acrescentar
       os arquivos a `**Colisão aceita:**` da onda. Se o plano veio do fallback
       por `depends_on`, a primeira resposta grava o plano derivado inteiro em
       `## Ondas`, já com a decisão aplicada. Registrar em "Discussões" do
       épico a colisão, a escolha e a data. Em seguida **refazer a validação do
       passo 3**; se ela falhar (ex.: card da onda seguinte depende do card
       adiado), desfazer a edição, mostrar a regra violada e perguntar de novo
     - Modo lote: aplicar só ao plano em memória, sem escrever em card. Grupo
       juntado usa o slug do primeiro card; grupo adiado sai da onda e continua
       em `1.not_started`
     - Cancelar → encerrar sem criar worktree, sem commitar e sem alterar o
       épico
   - Com as colisões resolvidas, apresentar o plano e pedir confirmação:
   ```
   🎯 Plano por ondas — épico "{nome}"

   Onda {N} (executar agora) — {g} grupos, {p} PRs
   - PR 1 — {nome}: {card-a} → {card-b}   ({repo}, {complexity} → {model | sessão})
   - PR 2 — {nome}: {card-c}               ({repo}, {complexity} → {model | sessão})
   - PR 3 — {card-d}                       ({repo}, {complexity} → {model | sessão})

   Ondas seguintes
   - Onda {N+1}: {cards}

   Ignorados em 1.not_started (fora do épico) ({n})
   - {card-e}

   Bloqueios e divergências
   - {nenhum | card/grupo: motivo}

   Colisões aceitas (conflito esperado no merge)
   - {nenhuma | {grupo-a} × {grupo-b}: {arquivos}}

   Ponto de partida por repositório
   - {repo}: {branch default | empilhado sobre feature/{anterior}}{, não publicado — sem envio nem PR}

   Cada grupo: worktree própria, cards em sequência, um PR em draft
   (no repositório não publicado: commits locais, sem PR).
   Grupos de repositórios diferentes rodam em paralelo
   (sem subagente: um grupo de cada vez, nesta sessão — passo 9).
   Confirma? (1. Sim  2. Não)
   ```
   - Em modo lote, listar os cards da lista e os ignorados por tipo, como antes
   - **Aguardar a resposta.** Não iniciar sem confirmação
   - **Esta confirmação é a autorização de commit/push/PR** exigida por
     `guidelines/conduct.md`: incluir essa autorização no prompt do subagente
   - A autorização vale **só para os grupos desta onda** e só para commit, push e
     PR **em draft** — no repositório não publicado, **só commit**. Não cobre
     merge, promoção do draft para "ready for review", apagar branch, nem os
     cards das ondas seguintes — cada onda é confirmada de novo

8. **Preparar uma worktree e uma branch por grupo:**
   - Só quando há grupos prontos para executar. O diretório atual **não** precisa
     ser o repositório do card: o mapa do passo 5 diz onde cada um roda. Sem
     nenhum repositório resolvido, todos os grupos estão bloqueados e a onda não
     roda
   - `slug-do-grupo`:
     - grupo declarado como `**PR {nome}**` → `{onda}-{nome}` normalizado
     - grupo de um card → o `slug` do card, preservando a convenção
       `feature/{slug-do-card}`
   - `branch` = `feature/{slug-do-grupo}`. Se a branch já existir, **bloquear o
     grupo** e reportar: ela pode conter trabalho anterior
   - `{ponto-de-partida}`: a base da pilha do passo 6 quando o repositório
     empilha; senão a branch default (`main`, preferindo-a a `master`)
   - Repositório publicado:
     - `git -C {repo} fetch origin --prune`
     - `git -C {repo} worktree add -b feature/{slug-do-grupo} {pai-do-repo}/{nome-do-repo}-wt-{slug-do-grupo} origin/{ponto-de-partida}`.
       A worktree nasce da base atualizada sem mexer no working tree principal
     - Empilhando, `origin/{ponto-de-partida}` precisa existir: a branch
       anterior já foi enviada com o PR dela. Ausente → bloquear o grupo
     - Sem remote configurado: avisar e criar a worktree a partir de
       `{ponto-de-partida}` local, reportando que a base pode estar
       desatualizada
   - Repositório não publicado: **sem `fetch`**. Criar a worktree a partir de
     `{ponto-de-partida}` local
     (`git -C {repo} worktree add -b feature/{slug-do-grupo} {caminho} {ponto-de-partida}`)
   - Falha ao criar a worktree → o grupo fica bloqueado e a onda não roda
   - **Uma worktree por grupo**: os cards do grupo rodam em sequência nela; grupos
     diferentes nunca compartilham working tree nem branch

9. **Disparar um subagente por grupo (grupos em paralelo):**
   - Um subagente por grupo, com contexto isolado, rodando **dentro da worktree do
     grupo** e executando os cards do grupo **em sequência**. O prompt:

     ```
     Você está trabalhando no grupo "{nome-do-grupo}" do épico "{épico}".

     Diretório de trabalho: {path-da-worktree}   ← worktree do grupo
     Repositório principal: {path-do-repo}
     Branch: feature/{slug-do-grupo} — já criada a partir de {ponto-de-partida}. NÃO crie outra.
     Empilhado sobre: {feature/{anterior} | nada — nasce da branch default}
     Repositório não publicado: {sim | não}

     Cards deste grupo, NESTA ORDEM (um commit set por card, na mesma branch):
       1. {card-a}
       2. {card-b}

     Para cada card, na ordem:

     a) /start-card "{card}"
        - A branch atual já é a do grupo: o comando pula checkout, pull e
          criação de branch
        - Move o card para 2.in_progress e atualiza o .agent_obsidian da worktree
        - Se o comando perguntar qualquer coisa, PARE e retorne o bloqueio: não
          há usuário neste fluxo

     b) /work-on-card "{card}" — modelo já decidido: execute nesta sessão
        - O modelo deste subagente já é o do card: o comando não pergunta
          sobre `complexity:`
        - Carrega o contexto da etapa conforme `guidelines/conduct.md`
          §"Carregamento de `guidelines/` — seletivo": `code guidelines.md` antes
          de escrever código, `commit guidelines.md` antes de commitar. **Não**
          carregue a pasta `guidelines/` inteira nem a memória operacional fora
          da área da tarefa
        - Carrega os cards dependentes pela leitura enxuta
        - Executa TODAS as tarefas pendentes do card
        - Marca tarefas, documenta "Discussões", preenche "Descrição Técnica" e
          "Conhecimento Adquirido"
        - Commita conforme `guidelines/commit guidelines.md`, deixando a história
          legível: o review vai ler os dois cards juntos
        - NÃO chame /review-card por card — o grupo inteiro tem um PR só

     Depois do ÚLTIMO card do grupo:

     c) Repositório publicado → /review-card "{último-card}"
        - Valida o grupo todo, faz push da branch e cria **UM** Pull Request
        - O título e o corpo do PR cobrem todos os cards do grupo, agrupados por
          assunto; citar cada card pelo nome
        - O PR DEVE ser draft: `gh pr create --draft ...`
        - Empilhado sobre feature/{anterior}: o PR usa `--base feature/{anterior}`
          e o corpo diz sobre qual PR está empilhado e que, depois do merge
          dele, esta branch é refeita sobre a branch default e a base do PR
          volta para ela
        - Move o último card para 3.in_review e grava pr_url e reviewed

        Repositório não publicado → NÃO rode /review-card (ele recusa:
        `guidelines/conduct.md` §Repositório ainda não publicado)
        - Ler `git log {ponto-de-partida}..HEAD` pelo critério de
          `guidelines/commit guidelines.md` §Verificação; histórico que reprova
          vira bloqueio no retorno, sem reescrever commits
        - Nenhum envio, nenhum PR
        - Mover TODOS os cards do grupo para 3.in_review com `status: In Review`
          e `reviewed: {hoje}`, sem `pr_url`

     d) Repositório publicado, para os DEMAIS cards do grupo (os que não foram
        o último):
        - Atualizar o frontmatter: `status: In Review`, `reviewed: {hoje}` e o
          mesmo `pr_url` do grupo
        - Mover cada um para 3.in_review preservando a subpasta de projeto
          (`guidelines/conduct.md` §Movimentação de cards no board)

     e) Ao final, remover `{path-da-worktree}/.agent_obsidian` e a própria
        worktree, do repositório principal:
        `git -C {path-do-repo} worktree remove {path-da-worktree}`
        - A branch feature/{slug-do-grupo} **permanece**: o /complete-card roda
          depois, no repositório principal, e é ele quem apaga após o merge

     REGRA CRÍTICA — PR em draft:
     - Um único PR por grupo, sempre draft
     - Repositório não publicado: nenhum fetch, pull, envio ou PR
     - Merge, promoção para "ready for review" e remoção de branch não fazem
       parte deste fluxo

     Ao final, retorne: status do grupo, branch, URL do PR (ou "não publicado"), cards concluídos vs
     pendentes, bloqueios encontrados, se a worktree foi removida e a carga de
     contexto (`📥 Contexto: {n} arquivos, {KB} KB`).

     O resumo é o contrato de retorno: conclusão, evidências e próximos passos.
     Não devolva diff, log, conteúdo de arquivo nem saída de comando
     (`guidelines/IA best practices.md` §1.2).
     ```

   - **Modelo do subagente:** vem do campo `complexity: low | medium | high`
     dos cards do grupo (sugerido pelo `/refine-card`); card sem ele usa o
     legado `model: haiku | sonnet | opus` como `low | medium | high`, e com os
     dois campos vale `complexity:`. No grupo de PR, vale a **maior**
     (`low` < `medium` < `high`), porque um subagente executa todos. A
     complexidade vira modelo pela tabela de `guidelines/IA best practices.md`
     §1.7 — no Claude Code, `low` = `haiku`, `medium` = `sonnet`, `high` =
     `opus`. Nenhum card com o campo → modelo da sessão (não passar modelo).
     Valor fora da lista → apontar no plano do passo 7 e usar o modelo da
     sessão. Fora do lote, o `/work-on-card` pergunta se executa num subagente
     com esse modelo (passo 3.1 dele)
   - Disparar os subagentes **em paralelo** — um por grupo. Grupos de
     repositórios diferentes não se cruzam, e no mesmo repositório cards que
     disputam arquivo estão no mesmo grupo, em ondas diferentes ou numa colisão
     que o usuário aceitou no passo 7
   - Cada subagente tem contexto isolado — não compartilham memória entre si
   - **Ferramenta sem subagente** (`guidelines/IA best practices.md` §1.6): o
     disparo acima é o caminho padrão; sem ele, a própria sessão executa o
     roteiro do prompt (passos a–e), dentro da worktree de cada grupo, **um
     grupo de cada vez** — sem paralelismo, sem contexto isolado e com o modelo
     da sessão (a `complexity:` dos cards não se aplica). Avisar isso no plano do
     passo 7, antes da confirmação. A worktree, a branch, o PR em draft e a
     regra do passo 10 não mudam

10. **Falha e bloqueio na onda:**
   - O **primeiro** bloqueio ou falha interrompe o despacho dos grupos restantes
     da onda: não dispare o próximo subagente
   - Deixar terminar o que já está rodando e consolidar o resultado deles
   - Grupo que falha no meio não abre PR: os cards já commitados ficam na branch
     do grupo, e o relatório diz em qual card parou
   - **Nenhuma onda seguinte é considerada** nesta execução
   - O relatório aponta o card/grupo, o motivo e o que fazer: resolver o
     bloqueio; para PR em draft, merge seguido de `/complete-card` manual. Só
     então rodar o comando de novo

11. **Consolidar resultados:**
   - Aguardar os subagentes despachados terminarem
   - Montar um relatório consolidado:
     ```
     🎯 Orquestração concluída — onda {N} de {total}

     ## Grupos processados ({g}) — {p} PRs

     ### ✅ Concluídos ({g})
     - PR 1 — {nome}: {card-a}, {card-b} → {url}
     - PR 2 — {nome}: {card-c}             → {url}

     ### ⚠️ Bloqueados ({g})
     - {grupo} → motivo: {bloqueio}

     ### ❌ Falharam ({g})
     - {grupo} → parou em {card}: {erro}

     ## Cards por estado
     - Em 3.in_review: {n}
     - Não executados nesta chamada: Onda {N+1}: {cards}

     ## Pilha por repositório (só quando empilha)
     - {repo}{, não publicado}: {branch default} → feature/{onda-1} → feature/{onda-3} → …

     ## Próximos passos
     - Revise os PRs em draft e marque como "ready for review" quando apropriado
     - Após o merge de CADA PR, use /complete-card nos cards daquele grupo — o
       mesmo PR cobre mais de um card
     - Empilhando: merge na ordem da pilha; depois de cada merge, refazer a
       branch seguinte sobre a branch default e trocar a base do PR dela
     - Repositório não publicado: nada a revisar no GitHub ainda; publicar segue
       `guidelines/conduct.md` §Repositório ainda não publicado
     - Rode /orchestrate-cards "{épico}" de novo para a próxima onda — empilhando,
       ela já pode rodar sem esperar o merge
     ```

12. **Verificar a limpeza:**
   - `git -C {repo} worktree list` não deve mostrar nenhuma worktree `-wt-` sobrando
   - Worktree que sobrou → informar o caminho e o comando de remoção; **não**
     executar `git worktree remove --force`
   - A branch de cada grupo concluído continua existindo, à espera do merge

13. **Não consolidar conhecimento automaticamente:**
   - O `/condense-memory` só roda após o merge (via `/complete-card`)
   - O orquestrador **não** deve chamar `/condense-memory`

## Notas Importantes

- O épico não é executado: ele fornece a ordem e é concluído por último, com
  `/complete-card`, quando todos os cards das ondas estiverem em `4.done`
- Card com `repo:` vazio é bloqueante de propósito. É o caso do card que **cria**
  o repositório: rode esse card fora do lote (`/start-card` + `/work-on-card` +
  `/review-card`), preencha `repo:` ao concluir e volte a orquestrar
- **Empilhar é escolha do usuário, gravada no épico.** Esperar o merge é o
  caminho seguro quando o review muda o código; empilhar evita parar entre
  ondas, ao custo de refazer as branches seguintes depois de cada merge.
  Repositório não publicado sempre empilha
- Duas fontes de ordem convivem: `## Ondas` no épico manda quando existe; os
  `depends_on` dos filhos são o fallback e o contrapeso da validação
- O link do filho para o épico é parentesco, não dependência: contá-lo como
  dependência criaria ciclo e nada rodaria (`guidelines/IA best practices.md` §8)
- **Um PR por grupo, não por card.** Review é o passo caro: cards que tocam os
  mesmos arquivos rodam em sequência na mesma branch e viram um PR só. Quem
  decide o agrupamento é o usuário, no refinamento do épico — o orquestrador só
  obedece ao plano e valida colisões (`guidelines/IA best practices.md` §"Sobreposição de arquivo entre cards")
- **Colisão entre grupos pergunta, não aborta.** Juntar no mesmo PR ou adiar
  é o recomendado; rodar em paralelo aceitando o conflito é escolha legítima do
  usuário. Nunca reagrupar por conta própria: o agrupamento é o que o usuário
  confirmou, e no modo épico a decisão fica gravada no `## Ondas`

## Casos de Uso

### Executar um épico, uma onda por vez
```
/orchestrate-cards "{nome-do-épico}"
```
Monta as ondas e os grupos de PR do épico, mostra o plano, confirma e executa
**só a onda atual**. Cada grupo roda numa worktree própria e gera um PR em draft;
grupos de repositórios diferentes rodam em paralelo. Depois do merge de cada PR,
`/complete-card` em todos os cards daquele grupo e rodar de novo para a próxima
onda.

### Trabalhar em todos os cards prontos (comportamento anterior)
```
/orchestrate-cards
```
Processa todos os cards de implementação em `1.not_started/` numa onda só, cada
um com PR em draft. Cards `report`, `investigation`, `experiment` e `epic` são
ignorados e informados no resultado; use `/work-on-card` e `/complete-card`
individualmente para esses tipos.

### Trabalhar em um subconjunto
```
/orchestrate-cards "autenticação"
```
Processa apenas os cards que casam com o filtro.