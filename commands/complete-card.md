---
description: Finaliza um card do board — confere os entregáveis do work_type, roda a verificação pós-deploy, move para 4.done e, em implementation, exige o PR mergeado, volta para a branch default e consolida a memória. Use depois do merge ou ao terminar um report, investigation, experiment ou epic.
---

Você é um assistente que gerencia um board Kanban em Obsidian e finaliza tarefas.

## Tarefa
Finalizar um card, movendo-o para "4.done" e garantindo que os entregáveis correspondam ao tipo de trabalho.

## Argumentos
- `<nome-do-card>`: (Opcional) Nome do card (sem extensão .md), caminho parcial ou caminho absoluto do arquivo do card — caminho é lido direto, sem busca (`guidelines/conduct.md` §Movimentação de cards no board). Se não fornecido, usa o card do `.agent_obsidian`

## Instruções

1. **Verificar configuração:**
   - Verificar se `$OBSIDIAN_VAULT_PATH` está definida

2. **Determinar qual card completar:**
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
     `$OBSIDIAN_VAULT_PATH/board/3.in_review/` e `2.in_progress/`
     (`guidelines/conduct.md` §Movimentação de cards no board)
   - Ler o card pela **leitura enxuta** (`guidelines/IA best practices.md` §6)
   - Ler `guidelines/card work types.md`
   - Diretrizes deste comando: `conduct.md`, `IA best practices.md` e
     `card work types.md`. `code guidelines.md` e `commit guidelines.md` não
     entram: o comando não escreve código nem histórico
     (`guidelines/conduct.md` §"Carregamento de `guidelines/` — seletivo")
   - Card sem `work_type` é `implementation`; valor desconhecido interrompe sem mover o card ou alterar estado
   - Para `implementation`, resolver o projeto do card:
     `python "{vault}/scripts/resolve_card_project.py" --card "{card}"` →
     `project_path` e `same_as_cwd`, usados nos passos 9 e 10. Erro do script
     interrompe sem mover o card ou alterar estado; card sem `repo:` (código 3) pergunta o repositório — `guidelines/conduct.md` §"Carregamento de contexto do card"
   - `implementation` com `unpublished: true` → **recusar** sem mover o card
     nem alterar estado: falta publicar o repositório e passar pelo PR
     (`guidelines/conduct.md` §Repositório ainda não publicado). Mostrar ao
     usuário como publicar
   - Verificar se o PR foi merged somente para `implementation`, se houver PR
   - **PR compartilhado por grupo:** um único PR pode cobrir vários cards
     (`**PR …**` no plano do épico). Cada card do grupo carrega o mesmo `pr_url`;
     basta validar que ele está merged, sem exigir um PR por card
   - São carregadas as guidelines e o contexto de card conforme `guidelines/conduct.md`
   - `report`, `investigation`, `experiment` e `epic` podem ser concluídos diretamente de `2.in_progress`, sem PR
   - Para `experiment` e `epic`, não executar nenhum comando Git

4. **Validar completude:**
   - Para `implementation`: **PR (`pr_url`) merged é o único bloqueio** — PR ausente ou não mergeado interrompe o comando (o trabalho não acabou). Com o PR mergeado, **o card vai para `4.done` sempre**: pendência ou problema não segura o card, vira trabalho novo:
     - **Tarefa pendente** (`- [ ]` de `### Tarefas`; a seção `### Verificação Pós-Deploy` não entra) → **criar direto, sem pedir confirmação,** um card de continuação (formato abaixo)
     - **"Descrição Técnica do que Foi Feito" ou "Conhecimento Adquirido pela IA" vazios** → preencher a partir do PR (`gh pr view --json title,body`) e dos commits da branch, sem perguntar (passo 6)
   - **Card de continuação** (somente `implementation` com PR mergeado):
     - Título `{título original} — continuação`; antes de criar, procurar no board (recursivo, todas as pastas de estado) card com esse título — se existir, reaproveitá-lo em vez de duplicar (o comando pode rodar duas vezes)
     - Criar em `board/1.not_started/{mesma subpasta de projeto}/` a partir de `templates/card/implementation.md`: `repo:` e `feature:` herdados, `origin: ai`, `created:` de hoje, `depends_on: ["[[{card original}]]"]`; o card original ganha o link em `dependents`
     - `### Descrição` aponta o card de origem e o PR (`pr_url`) e diz por que o trabalho passou adiante; `### Tarefas` leva só as tarefas que faltaram, e `### Verificação Pós-Deploy` fica vazia para o `/refine-card` avaliar
     - No card original, cada tarefa pendente ganha o marcador ` → [[{título original} — continuação]]` (continua `- [ ]`: o histórico preserva o que não foi feito aqui)
   - Para `report`: todas as tarefas concluídas, documento presente em `docs/{projeto}/reports/` no vault e caminho registrado em "Documento Produzido"
   - Para `investigation`: todas as tarefas concluídas; descobertas, conclusões e referências registradas em "Descobertas e Conclusões" e "Referências"; documento em `docs/{projeto}/investigations/` é opcional
   - Para `experiment`: todas as tarefas concluídas; ferramenta e resultado presentes na pasta atual; caminho relativo e instruções de uso registrados em "Ferramenta e Resultado"
   - Para `epic`: todas as tarefas concluídas e **todos os cards das ondas em `4.done`**. Card de onda ainda em `1.not_started`, `2.in_progress` ou `3.in_review` impede a conclusão — o épico é o último a fechar
   - ✅ Seção "Discussões" documentada? (leitura sob demanda)

5. **Verificar pós-deploy (antes de mover para `4.done`):**
   - Aplicável somente a `implementation`. `report`, `investigation`, `experiment` e `epic` pulam este passo
   - **A avaliação já vem do refinamento** (`guidelines/IA best practices.md` §7, que guarda os dois testes):
     - Linha `**Não se aplica:** …` → aceitar sem reavaliar do zero; reavaliar só se o card mudou de escopo desde então. Informar o motivo no resumo final, **não** escrever nada em "Conhecimento Adquirido pela IA" e seguir para o passo 6
     - Tabela preenchida → seguir abaixo
     - **Seção vazia (card antigo, nunca avaliado)** → avaliar agora pelos dois testes; falhou algum → mesmo caminho da linha "Não se aplica"
   - **Ler a seção `### Verificação Pós-Deploy` do card.** Cada item precisa de onde olhar, o que se espera ver, janela e critério de falha. Item sem "onde olhar" ou sem critério de falha **não é executado**: perguntar ao usuário em vez de inferir (`conduct.md` §Honestidade técnica)
   - **A consulta mora na memória, não no card.** Seguir o ponteiro que o card faz (ex: `condensed memory/features/deploy-n8n.md`, §"Validação de memória pós-deploy (três sinais)" e §"Retenção de imagens e rollback"). Não duplicar a consulta no card nem inventar caminho novo
   - **Esperar o deploy, com janela limitada:**
     - Antes de verificar, confirmar que o deploy já rodou, pelo sinal que o card declara (ex: uptime do container, `gh run list`/`gh run watch` do workflow, hora do último deploy). Não presumir pelo horário do merge: deploy e merge são eventos diferentes
     - Polling com janela explícita e curta — alguns minutos, nunca mais que um turno. Esperar em silêncio por horas não é opção
     - **Janela fechada sem deploy → concluir mesmo assim.** Todos os itens viram arquivo em `tasks/` (com prazo, `templates/tasks/verificacao-pos-deploy.md`), registrados como `pendente (arquivo em tasks/)`, e o comando segue para o passo 6. O `/check-tasks` verifica depois; o card não fica esperando em `3.in_review`
   - **Classificar cada item em imediato ou com prazo:**
     - **Imediato** — observável na sessão (log recém-escrito, healthcheck, uptime, estado no banco). Executar agora e registrar o desfecho na própria linha: `verificado` ou `falhou`
     - **Com prazo** — só faz sentido depois de um intervalo ("até as próximas 24h"). Não executar agora: gravar o arquivo em `tasks/` seguindo `templates/tasks/verificacao-pos-deploy.md`, com data de vencimento, e registrar a linha como `pendente (arquivo em tasks/)`
   - **Leitura de ambiente — decisão registrada.** Invocar o `/complete-card` **é** o pedido explícito de leitura do ambiente exigido por `conduct.md` §Ambientes, com três limites: (a) somente consultas de leitura; (b) somente as declaradas na seção do card; (c) comando fora da lista ou que escreva em qualquer ambiente → **parar e perguntar**. Anunciar cada leitura antes de executar, para a origem do dado ficar rastreável
   - **Desfecho por item:**
     - `verificado` → registrar o que foi observado, na linha e em "Conhecimento Adquirido pela IA"
     - `falhou` → **criar direto** o card de correção, sem pedir confirmação (`implementation` em `1.not_started/{mesma subpasta}`, título `{título original} — correção`, `repo:`/`feature:` herdados, `origin: ai`, `depends_on` no card original, com o item que falhou e o que foi observado; mesma checagem de duplicidade do card de continuação) e **seguir** com a conclusão. A falha **não bloqueia** o `4.done` nem a consolidação
     - `pendente com prazo` → arquivo em `tasks/`, e o card segue concluindo
   - **Escrever o resultado em "Conhecimento Adquirido pela IA":** uma entrada curta por desfecho imediato, com o que foi observado, onde e quando. É o que a consolidação lê — verificação não registrada aqui não chega à memória
   - **Oferecer o agendador (nunca silencioso):** para cada arquivo gravado em `tasks/`, oferecer o **agendador da ferramenta em uso** (tabela de `guidelines/IA best practices.md` §1.6) que chama o `/check-tasks` na data de vencimento, e cron/Agendador de Tarefas do sistema como opção que vale para qualquer ferramenta. Criar somente com aprovação explícita. Sem agendador disponível ou não confirmado para a ferramenta, **não** criar nada: informar que o disparo ficou a cargo do usuário (chamada manual do `/check-tasks` ou cron/Agendador de Tarefas apontando para ele)

6. **Completar documentação:**
   - `implementation` com PR mergeado: preencher "Descrição Técnica do que Foi Feito" e "Conhecimento Adquirido pela IA" vazias a partir do PR e dos commits, **sem perguntar**
   - Demais tipos: se algo estiver faltando, perguntar ao usuário ou completar automaticamente

7. **Atualizar frontmatter do card:**
   - Atualizar campos no frontmatter YAML:
     ```yaml
     status: Done
     completed: {YYYY-MM-DD}
     ```
   - Se PR existir, atualizar:
     ```yaml
     pr_status: Merged
     ```
   - Calcular tempo total baseado nas datas de `started` e `completed`

8. **Mover o card:**
   - `implementation`: mover de `3.in_review/` para `4.done/`
   - `report`, `investigation`, `experiment` e `epic`: mover de `2.in_progress/` para `4.done/`
   - Preservar a subpasta de projeto e verificar o resultado:
     `guidelines/conduct.md` §Movimentação de cards no board

9. **Limpar .agent_obsidian:**
   - Ler `.agent_obsidian` do diretório atual (se existir)
   - Manter todos os campos existentes (version, vault_path, guidelines_path, condensed_memory_path)
   - Atualizar `current_card` para `null` somente se ele apontar para o card que está sendo concluído
   - Gravar o arquivo de volta preservando a estrutura completa

10. **Voltar para a branch default e apagar a branch do card:**
   - Aplicável somente a `implementation`. Para `report`, `investigation`, `experiment` e `epic`, não executar nenhum comando Git.
   - Card de outro projeto: todos os comandos Git deste passo rodam com `git -C "{project_path}"`
   - Detectar a branch default do repositório (`main`/`master`), preferindo `main` quando ambas existirem
   - Ler a branch do card no frontmatter (`branch:`)
   - Verificar alterações não commitadas: `git status --short`
     - Se houver, **parar e avisar** — trocar de branch pode perder trabalho ou arrastar alterações para a branch errada. Perguntar o que fazer (commit, stash ou cancelar)
   - Executar: `git checkout {branch-default}`
   - Executar: `git pull` na branch default
     - Se o pull falhar (conflito, sem upstream, sem remote), **parar e reportar**. Não apagar a branch sobre estado desatualizado
     - Se não houver remote configurado, avisar e seguir
   - Apagar a branch do card: `git branch -d {branch-do-card}`
     - **Branch compartilhada por grupo de PR:** quando o card faz parte de um
       grupo (`/orchestrate-cards` com `**PR …**` no épico), vários cards apontam
       para a mesma branch. Se ela já não existir, foi apagada ao concluir o card
       anterior do grupo: **não é erro** — confirmar com
       `git branch --list {branch-do-card}` e seguir
     - Usar `-d` (não `-D`): se o git recusar por commits não mergeados, **parar e reportar** em vez de forçar. Branch não mergeada apagada com `-D` perde trabalho
     - **Squash merge faz o `-d` recusar mesmo com o PR merged.** O squash cria um commit novo na base, então os commits da branch não são ancestrais dela e o git não os reconhece como mergeados. Antes de reportar como problema, confirmar que o conteúdo está na base: `git diff --stat {branch} {default}` deve vir vazio. Se vier vazio, o merge está completo e a recusa é esperada — informar o usuário e deixar a decisão de apagar com `-D` para ele, já que `-D` é destrutivo
     - Se a branch do card for a própria branch default, não apagar nada
   - Se o remoto ainda tiver a branch, informar o comando de limpeza (`git push origin --delete {branch-do-card}`) sem executá-lo — apagar branch remota é ação destrutiva que exige pedido explícito

11. **Consolidar conhecimento automaticamente:**
   - `implementation`: manter o fluxo atual e executar `/condense-memory "{nome-do-card}"` automaticamente
   - `report`: não chamar `/condense-memory`
   - `investigation`: se houver conhecimento potencialmente reutilizável, perguntar se o usuário confirma a consolidação. Só após resposta afirmativa executar `/condense-memory "{nome-do-card}"`; resposta negativa conclui o card sem memória
   - `experiment` e `epic`: nunca chamar `/condense-memory`, mesmo após pedido explícito; conhecimento, resultados e referências permanecem somente no card

12. **Confirmar:**
   ```
   ✅ Card concluído!

   📝 Card: nome-do-card.md
   🔀 Movido: 3.in_review → 4.done
   🌿 Branch: {branch-do-card} → {branch-default} (branch do card apagada)
   🎉 Tarefa finalizada com sucesso!

   📊 Resumo:
   - Tarefas completadas: X
   - PRs merged: Y
   - Cards criados: {continuação/correção com link, ou nenhum}
   - Itens enviados para tasks/: {arquivos, ou nenhum}
   - Conhecimento documentado: ✅
   - Verificação pós-deploy: {não se aplica (motivo) | N imediata verificada | N falhou | N com prazo em tasks/}

   💡 Conhecimento consolidado:
   - Card processado e adicionado à condensed memory
   - Aprendizados disponíveis para futuras tarefas
   ```
   - Usar o resumo de branch e memória acima somente para `implementation`
   - Sempre informar o desfecho da verificação pós-deploy para `implementation`: quando não se aplica, dizer qual dos dois testes falhou; quando tem item falhando, citar o card de correção criado; quando a janela de deploy fechou, dizer que os itens foram para `tasks/` e o card foi concluído mesmo assim
   - Sempre listar os cards de continuação/correção criados e as tarefas pendentes que foram passadas adiante
   - Para `report` e `investigation`, informar o caminho dos documentos no vault e que nenhum Git foi executado; memória de relatório: não aplicável; investigação: indicar se o usuário confirmou ou recusou a consolidação
   - Para `experiment`, informar que o card foi concluído sem Git ou consolidação de memória e que os artefatos continuam na pasta atual até limpeza manual
   - Para `epic`, informar quantos cards filhos foram concluídos, que nenhum Git foi executado e que a coordenação terminou

## Notas Importantes
- Não delete informações ao mover o card, preserve todo o histórico
- A verificação pós-deploy é o passo 5: ela roda **antes** do movimento para `4.done`, porque depois dele o card está concluído e a memória já foi escrita. Nenhum estado novo no board representa "aguardando verificação" — o que não é imediato vira arquivo em `tasks/`
- Em `implementation`, PR mergeado = card em `4.done`, sempre; só o PR não mergeado bloqueia. Pendências e falhas viram card novo (`origin: ai`), criado sem confirmação e citado no resumo
- Não criar o agendamento em silêncio: sem aprovação do usuário, só gravar em `tasks/` e informar que o disparo ficou com ele
- Para relatórios e investigações, informar que os documentos no vault são alterações locais e não foram commitados
- Para experimentos, não apagar os artefatos ao concluir; a limpeza é manual
