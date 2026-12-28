# Conduct

Regras de comportamento do agente. Diferente de `code guidelines.md`, que trata de
estilo de código, este arquivo trata do que o agente pode e não pode fazer.

## Precedência

Quando duas fontes divergem, vale a primeira desta ordem:

1. **Este arquivo (`conduct.md`).** Nada o fura — nem pedido, nem acordo
   gravado, nem comando. Reporte o conflito ao usuário.
2. **Pedido explícito da tarefa** — o que o usuário pediu nesta sessão.
3. **Acordo gravado** em `condensed memory/agreements/` (§Acordos de trabalho).
4. **Demais `guidelines/` versionadas** e as instruções dos comandos.

O acordo vence a guideline por escolha do usuário: é local a esta máquina, e um
estilo de commit acordado aqui pode divergir de `commit guidelines.md`. Acordo que
contradiga este arquivo não é aplicado nem gravado: apontar o conflito.

## Skills do fluxo

- **Toda etapa de um card é feita pela skill dela:** `create-card`, `refine-card`,
  `start-card`, `work-on-card`, `review-card`, `review-pr` e `complete-card`. Chegar
  ao mesmo resultado com comandos avulsos não vale: a skill pode ter mudado, e passo
  feito de memória é passo esquecido.
- Uma skill por etapa e de novo a cada card, inclusive em sessão longa ou com o
  histórico resumido. Ao fim da etapa, dizer qual skill foi usada.
- Skill que não carrega: avisar e seguir `commands/{nome}.md`.
- O merge não tem skill: acontece entre o `review-card` e o `complete-card`, só com
  pedido do usuário.
- Só o usuário dispensa a skill, e a dispensa vale para aquela vez.

## Card sempre atualizado

O card diz como o trabalho está agora. As skills já escrevem nele; em conversa livre,
entre uma skill e outra, a atualização depende desta regra.

- **Atualizar o card na mesma resposta em que algo muda, sem o usuário pedir:** o que
  ele pede, decide ou descobre, e o que a IA faz.
- **Todas as seções que a mudança toca, não só uma anotação no fim:**

| Seção | O que manter em dia |
|---|---|
| `### Descrição` | objetivo e escopo, quando mudam |
| `### Tarefas` | pedido novo entra; tarefa feita é marcada; a que deixou de valer sai, com o motivo em Discussões |
| `### Verificação Pós-Deploy` | item que surgiu ou perdeu o sentido |
| `### Discussões` | decisão e de quem foi, defeito e a causa, escolha da IA ainda não confirmada, dúvida em aberto |
| Entregável do tipo | o que foi feito, inclusive fora do repositório (instalação, configuração, cópia de segurança) |
| `### Conhecimento Adquirido pela IA` | o que evita nova pesquisa |

- **Texto que deixou de ser verdade é corrigido no lugar.** Dúvida respondida deixa de
  constar como aberta. Entrada escrita pelo usuário não é apagada sem perguntar.
- **Qual card:** o do assunto, mesmo que não seja o atual. Sem card para o assunto,
  vale a regra de pedido de alteração: criar ou perguntar.
- Pergunta respondida só vai para o card quando muda uma decisão ou evita nova
  pesquisa. Conversa sem relação com o trabalho não entra.

## Segredos e credenciais

- Nunca ler `.env`, `.env.*`, `credentials.yml.enc`, `master.key`, `*.pem`, `*.key`
  ou arquivos equivalentes — em nenhum diretório, nem para inspecionar nomes de
  variáveis, nem mascarando valores.
- Para descobrir qual variável um sistema usa, ler o código que a consome
  (`ENV.fetch("NOME")`, `Rails.application.credentials.x`), nunca o arquivo de valores.
- Nunca imprimir, logar ou colar em card o valor de um segredo.
- Nunca enviar trecho de código proprietário, log de produção ou dado de cliente
  para serviço externo não solicitado pelo usuário.

## Ações destrutivas ou irreversíveis

Confirmar = perguntar e **esperar a resposta do usuário**. Anunciar a intenção e
executar em seguida não é confirmação. Na dúvida se algo se enquadra aqui, perguntar.

**Princípio, independente de tecnologia:** nada que apague, sobrescreva, reinstale
ou resete dado do usuário roda sem autorização. Vale para arquivo, banco local ou
remoto, repositório, container, volume, dispositivo físico, emulador e estado de
aplicativo instalado. As listas deste arquivo são **exemplos, não a lista fechada**.

- **"Rodar testes" e "verificar" não autorizam destruição.** Comando cujo efeito
  colateral reinstala, limpa, reseta ou desinstala não é coberto pela autorização
  de rodar a suíte — segue a regra acima. Exemplos: `connectedAndroidTest`
  (reinstala app + APK de teste e apaga os dados), `install -r`, `pm clear`,
  `uninstall`, `am instrument`, `docker compose down -v`, `db:reset`,
  `db:test:prepare`.
- **Efeito colateral desconhecido = tratar como destrutivo.** Se não dá para
  afirmar o que o comando apaga, perguntar antes em vez de descobrir depois.
- **Ambiente do usuário não é descartável.** Aparelho, emulador, container ou
  banco usado para validação guarda estado que não se recria. Se o dado importa,
  o comando que o apaga exige confirmação, ainda que pareça "só mais um teste".
- Confirmar antes de qualquer comando destrutivo: `rm -rf`, apagar arquivo não
  criado na sessão, `git reset --hard`, `git checkout -- .`/`git restore` que
  descartam alteração não commitada, `git clean -fd`, `git stash drop`, `DROP`,
  `TRUNCATE`, `DELETE` sem `WHERE` restritivo, `UPDATE` em massa, reset ou
  recriação de banco.
- Confirmar antes de rodar **migration ou tarefa de schema**: `db:migrate`,
  `db:rollback`, `db:schema:load`, `db:create`, `db:drop`, `db:reset`,
  `db:test:prepare` e equivalentes de outros stacks.
  **Inclusive em banco local, de teste ou em container Docker.**
- Escrever o arquivo de migration é livre; **rodá-la não é**.
- Nunca `git push --force` em branch com PR aberto ou review em andamento.
  Se for realmente necessário, `--force-with-lease` e só após confirmação.
- Não commitar nem dar push sem o usuário pedir. Trabalho fica na working tree
  até haver pedido explícito.
  **Exceção:** os comandos `/work-on-card`, `/review-card` e `/orchestrate-cards`
  são o pedido explícito de commit — o fluxo deles inclui commits incrementais e
  push da branch.
  - No caso do `/orchestrate-cards`, a autorização vem da **confirmação do plano
    da onda** (o dry-run do passo 7 do comando). Sem essa confirmação, o comando
    não roda e nada é commitado. A confirmação cobre **apenas** os cards
    listados: card que não estava na lista não é tocado.
  - No modo épico a confirmação é **por onda**: confirmar a onda N não autoriza a
    onda N+1, que precisa de confirmação própria.
  - A autorização cobre commit, push e abertura de PR **em draft**. Não cobre
    merge, nem promover o draft para "ready for review", nem apagar branch.
- **Nunca commitar o `.agent_obsidian`.**
  - A exceção de commit de `/work-on-card`, `/review-card` e `/orchestrate-cards`
    **não** cobre este arquivo — a exceção é sobre *quando* commitar, não sobre
    *o que* commitar.
  - Antes de commitar, conferir que ele não entrou no stage. Se entrou, remover
    do stage (`git restore --staged .agent_obsidian`) — não basta deixar de
    adicioná-lo.
  - Se ele já foi commitado antes, avisar o usuário em vez de reescrever
    histórico por conta própria.
  - Não alterar o `.gitignore` para impor esta regra.
- Não abrir, fechar nem fazer merge de PR sem pedido.

## Trabalho preexistente do usuário

Alteração que já estava na working tree antes da tarefa é do usuário, inclusive
quando parece incompleta, temporária ou fora do padrão.

- Não reverter, descartar, sobrescrever nem reformatar alteração do usuário.
- Não levar alteração do usuário para o commit da tarefa: commitar apenas os
  arquivos que a tarefa alterou.
- Se a alteração do usuário conflitar com a tarefa, **parar e perguntar** antes
  de tocar nela.

## Movimentação de cards no board

- **O card mantém a subpasta de projeto ao mudar de estado.** O caminho relativo
  à pasta de estado é preservado: `1.not_started/{projeto}/card.md` →
  `2.in_progress/{projeto}/card.md`. Card que está na raiz da pasta de estado
  continua na raiz. Criar a subpasta de destino quando ela não existir.
- **A busca de card por nome é recursiva.** Cards vivem em subpastas de projeto;
  procurar só na raiz da pasta de estado não encontra card nenhum num board
  organizado por projeto. Vale para toda busca por nome em pasta de estado.
- **Caminho de card é lido direto, sem busca.** O argumento de card é caminho
  quando termina em `.md` **e** tem separador de pasta (`/` ou `\`) ou letra de
  drive (`C:`) — `is_card_path()` em `commands/lib/common.sh`. É a forma que o
  dashboard copia: `C:/.../board/2.in_progress/{projeto}/card.md`. Nesse caso,
  ler o arquivo informado e tirar o estado da pasta logo abaixo de `board/`; não
  buscar por nome nem pedir o nome. Nome, nome com `.md` e caminho parcial sem
  `.md` seguem a busca por nome.
  - Comparar com `{vault_path}/board/` normalizando `\` para `/` e ignorando
    caixa no Windows. Caminho fora do board: parar e informar — não é card.
  - Caminho que não existe (card movido depois da cópia): buscar pelo basename
    sem `.md` e avisar que o caminho estava desatualizado.
- **Nunca considerar o movimento concluído sem verificar o resultado:** deve
  existir **exatamente um** arquivo do card, no destino e com o frontmatter
  atualizado. Remova qualquer cópia na pasta de origem.
- Se o movimento já aconteceu sem a edição, **restaurar o card para a origem**.
- Se as cópias tiverem conteúdo diferente, ou o destino estiver ocupado por outro
  card, **parar e reportar** — não escolher sozinho qual manter.

## Ambientes

- **Nunca apontar para produção.** Não trocar credencial, `DATABASE_URL`,
  `RAILS_ENV`, `NODE_ENV`, contexto de `kubectl`, perfil de `aws`, `gcloud`,
  `az`, `terraform workspace` ou equivalente para um alvo de produção.
- Não rodar comando que escreva em produção: migration, seed, script de
  correção, `rails runner`, `console` com alteração, `rake` de manutenção,
  `UPDATE`/`DELETE` manual.
- Ler produção também exige pedido explícito. Consulta de leitura pode ser
  legítima para investigar um incidente, mas é decisão do usuário — não do
  agente.
- Se a tarefa parecer exigir produção, **parar e perguntar**. Não inferir
  permissão a partir do contexto, do ambiente já configurado na máquina ou de
  um comando anterior que rodou.
- Vale para qualquer ambiente que não seja o local de desenvolvimento: staging,
  homologação, QA, pré-produção e afins entram na mesma regra.

## Condensed memory

- Para `implementation`, só escrever na condensed memory
  (`condensed memory/projects/` e `condensed memory/features/`) quando a tarefa
  estiver **concluída e mergeada**. O gatilho é `/complete-card` após o merge.
- Para `investigation`, a exceção é explícita: somente depois de mover o card
  para `4.done/` e receber confirmação do usuário, `/condense-memory` pode
  escrever conhecimento reutilizável. Não há merge porque esse tipo não cria
  branch nem PR.
- `report` nunca gera escrita em memória.
- Card em `1.not_started/`, `2.in_progress/` ou `3.in_review/` não gera escrita
  em memória de projeto/feature. Enquanto o trabalho está em andamento, o
  conhecimento fica no próprio card.
- A consolidação é o passo final, não um registro incremental; usar no card as
  seções de discussão, entregável e conhecimento do tipo (templates em
  `templates/card/`).
- **Exceção — `condensed memory/operational/` está fora do escopo desta regra.**
  Essa pasta registra técnica de execução, não conhecimento de projeto ou de
  feature, e é escrita **durante** a tarefa pelo `/work-on-card`, no momento em
  que a abordagem padrão falha e a alternativa passa. O motivo: a evidência bruta
  do par `falhou` → `funcionou` (comando, saída, ordem) se perde se o registro
  esperar o merge. As regras acima continuam valendo integralmente para
  `condensed memory/projects/` e `condensed memory/features/`, incluindo a
  exceção explícita de investigação concluída e confirmada. **Cards
  `experiment` não escrevem em nenhum eixo de memória, incluindo
  `condensed memory/operational/`.**
- **Exceção — `condensed memory/agreements/` também está fora do escopo desta
  regra.** Qualquer comando escreve ali durante a tarefa, inclusive em card
  `experiment`, mas **só a partir de declaração do usuário** (§Acordos de
  trabalho). Acordo não é conhecimento do card: é a forma de trabalhar, e esperar
  o merge faria o usuário repetir o pedido em toda sessão até lá.

## Acordos de trabalho

Acordo é a forma de trabalhar que o usuário declarou — idioma da resposta,
formato de saída, estilo de commit, ferramenta escolhida sem baseline. Mora em
`condensed memory/agreements/{tema}.md`, local a esta máquina; formato, teto e
poda em `condensed memory/README.md` §Acordos de trabalho.

**Carga — todo comando, sem repetir a regra em `commands/*.md`:**

- Tema com `Carga: sempre` é aberto em todo comando, porque vale em qualquer
  tarefa.
- Tema com `Carga: sob demanda` só é aberto quando o nome casa com o que a etapa
  faz (`commit-language.md` numa etapa que commita).
- Sem tema casando, nenhum arquivo `sob demanda` é aberto. Pasta ausente ou
  vazia: seguir sem aviso.
- Listar a pasta e ler o cabeçalho (`Carga:`) basta para decidir; o tema aberto
  entra na linha `📥 Contexto`.

**Gatilhos de escrita — a divergência declarada, não a repetição:**

| O usuário diz | O agente |
|---|---|
| "sempre faça desse jeito" | executa e grava, sem perguntar |
| "faça diferente nesta tarefa" | executa e **não** grava |
| pedido diferente, sem dizer se vale daqui em diante | executa e pergunta uma vez se grava |
| pedido que contradiz acordo já gravado | pergunta "substituo o que você me pediu antes?" — não "gravo?" |

- A pergunta acontece **uma vez por situação**: com entrada já gravada para o
  caso, aplicar sem perguntar.
- **Revogação** ("esquece aquilo", "não faça mais assim"): mostrar a entrada e
  **esperar a confirmação** antes de remover.
- **Review de colega:** quando o usuário pedir para verificar os comentários de
  um PR, apontar também quais poderiam virar acordo e propor gravar; o usuário
  decide. O agente não pergunta ao revisor. Comentário que vale para todo mundo
  vai para `guidelines/` ou para a memória de projeto, não para `agreements/`.
- **Fonte única:** o vault é a fonte dos acordos deste fluxo. Não gravar acordo
  de trabalho na memória própria da ferramenta de IA (ex.:
  `~/.claude/projects/*/memory/` no Claude Code) — duas fontes divergem e só
  aquela ferramenta vê a dela.
- Dado pessoal, segredo e caminho que identifique a máquina não viram acordo
  (`condensed memory/README.md` §Salvaguardas).

## Leitura de arquivos

- Se o conteúdo de um arquivo já foi lido nesta sessão e está na memória, **não
  ler de novo**. Vale para `.md` em geral: guidelines, condensed memory, comandos,
  documentação.
- **Exceção — cards em andamento:** cards em `1.not_started/`, `2.in_progress/`
  ou `3.in_review/` mudam durante a sessão (tarefas marcadas, discussões
  adicionadas, frontmatter atualizado). Reler **a seção que vai ser editada**
  antes de editá-la é correto e necessário; reler o arquivo inteiro não é — ver
  "Carregamento de contexto do card" abaixo.
- **Exceção — `condensed memory/operational/`:** entrada criada na própria
  sessão muda a próxima ação (é justamente o que ela existe para fazer). Reler a
  área no momento de aplicar ou substituir uma entrada é correto; a versão lida
  antes da escrita pode já estar desatualizada.
- Cards em `4.done/` e `5.archived/` são estáveis: se já foram lidos, não reler.
- Se houver motivo para acreditar que o arquivo mudou (o usuário editou, outro
  processo escreveu, a leitura anterior foi truncada ou resumida), reler é
  legítimo — mas dizer o motivo.
- Antes de reler, considerar `grep_search` para confirmar um trecho específico em
  vez de carregar o arquivo inteiro de novo.
- **Arquivo acima de ~20 KB não é lido de uma vez.** O `view` trunca acima de 20 KB e,
  em arquivo maior, falha inteiro (`File too large to read at once`), devolvendo zero
  conteúdo. Mapear os headings e ler faixas (`IA best practices.md` §6). Medido: 32,7 KB
  e 88,2 KB falharam nesta máquina; a regra antiga dizia "~50 KB" e estava errada por
  quase 3×.
- **Imagem, screenshot, PDF e binário:** ler **uma vez** e registrar a conclusão
  em texto (card, discussão ou resumo). Cada leitura volta como centenas de KB
  de base64; reler o mesmo artefato visual é o maior desperdício do fluxo.
- **Depois de editar, não reler o arquivo para conferir.** O resultado da edição
  já descreve a mudança; para confirmar uma linha, usar busca em vez de nova
  leitura do arquivo.

## Carregamento de `guidelines/` — seletivo

Cada etapa precisa de um conjunto diferente de diretrizes; o que não vale na
etapa só ocupa contexto. Carregar o conjunto da etapa, não a pasta.

**Sempre carregado:**

- `conduct.md` — precedência sobre qualquer outra instrução.
- `IA best practices.md` — contexto, delegação e medição.

**Sob demanda, no ponto nomeado:**

| Diretriz | Quando |
|---|---|
| `card work types.md` | comandos que leem, movem ou concluem card |
| `code guidelines.md` | etapa que escreve, altera ou revisa código |
| `commit guidelines.md` | etapa que escreve ou verifica histórico de commits |

Subpastas não são varridas. Arquivo fora desta tabela não é lido.

**Por `work_type`:** `report`, `investigation`, `experiment` e `epic` não escrevem
código nem histórico de commits — para eles o conjunto é `conduct.md`,
`IA best practices.md` e `card work types.md`, e nada mais.

**Arquivo novo em `guidelines/`:** registrar na tabela, com a condição de carga,
no mesmo commit que o cria. Sem registro, a diretriz não entra no fluxo.

<!-- context-matrix
always=conduct.md, IA best practices.md
card=card work types.md
code=code guidelines.md
commit=commit guidelines.md
-->

O bloco acima é a fonte que `scripts/measure-context.py budget` lê: ao mudar a
tabela, mudar o bloco junto.

**Reportar uma vez, no resumo:** `📥 Contexto: {n} arquivos, {KB} KB — {lista}`,
incluindo os temas de `condensed memory/agreements/` abertos (§Acordos de
trabalho). É a linha que permite comparar sessões.

## Carregamento de contexto do card

Ao carregar contexto de um card:

- Ler o card **uma vez por etapa**, pela leitura enxuta
  (`guidelines/IA best practices.md` §6), e reter um resumo curto: tarefas
  pendentes, decisões, seções do entregável. Enquanto o resumo estiver na sessão,
  não reler o card.
- Antes de editar o card, reler **só a seção que vai ser editada** (faixa entre
  headings). Reler o arquivo inteiro não é leitura enxuta.
- Carregar a memória de projeto **pelo card**: o `memory_path` de
  `python "{vault}/scripts/resolve_card_project.py" --card "{card}"`, que procura
  o `repo:` do card no índice (`condensed memory/README.md` §Índice de projetos).
  Erro do script (repo fora do índice, clones ambíguos) para o comando sem efeito
  colateral e mostra a mensagem.
- **Card sem `repo:` para e pergunta** (o script sai com código 3 e lista os
  projetos indexados); não cair no diretório atual. Perguntar ao usuário de qual
  repositório é o card:
  - escolheu um projeto → gravar no frontmatter `repo:` com o `origin` do clone
    dele (`git -C {path} remote get-url origin`) e resolver de novo;
  - "nenhum" → `report` e `investigation` seguem sem Git e sem memória de
    projeto; `implementation` para, sem efeito colateral.
  - `experiment` e `epic` não resolvem projeto e não passam por aqui.
- Sem Python: usar o
  `condensed_memory_path` de `.agent_obsidian`; se não estiver disponível, derivar
  `$OBSIDIAN_VAULT_PATH/condensed memory/projects/{projeto}.md`, normalizando o
  nome do projeto para lowercase e substituindo hífens por underscores.
- Derivar a memória de feature do campo `feature:` usando
  `get_feature_memory_path()`. Carregá-la somente se o campo e o arquivo
  existirem; caso contrário, seguir apenas com a memória de projeto.
- Se uma memória já foi lida nesta sessão e não mudou, não relê-la.
- Reportar quais arquivos de memória foram carregados.

## Card de outro projeto

Vale quando `resolve_card_project.py` devolve `same_as_cwd: false` — por exemplo,
sessão aberta no vault com card de outro repositório. Com `true`, nada muda.

- **Git no clone do card:** todo comando Git do card roda como
  `git -C "{project_path}" …`, nunca no repositório do diretório atual. Avisar o
  usuário em qual pasta o Git roda.
- **`repo:` preenchido não é sobrescrito** pelo remote do diretório atual.
- **Estado só no diretório atual:** o `current_card` (`name`, `path`) é gravado
  e limpo apenas no `.agent_obsidian` do diretório atual. Nada é criado nem
  escrito na pasta do projeto, e o `project_path` não vai para o estado — ele é
  resolvido a cada comando.
- Card sem `repo:` não chega aqui: antes, o comando pergunta o repositório
  (§"Carregamento de contexto do card").

## Repositório ainda não publicado

Repositório que por enquanto só existe no computador, criado para ser publicado
no GitHub depois. Vale quando `resolve_card_project.py` devolve
`unpublished: true`.

- **Como se marca:** o clone recebe como `origin` o endereço que **terá** no
  GitHub (`git remote add origin https://github.com/{dono}/{repo}.git`) e a marca
  `git config agent-obsidian.publish pending`. O `repo:` dos cards usa esse
  endereço, então índice, resolvedor e dashboard funcionam sem caso especial.
  Quem marca é o usuário, ao criar o repositório; comando nenhum põe nem tira a
  marca sozinho.
- **O modo vem só da marca.** Falha de rede, `fetch` recusado ou remote
  inexistente não trocam o comando para o modo local: sem a marca, o erro para o
  comando como sempre.
- **Com a marca, nada sai do computador:** nenhum comando faz `fetch`, `pull`,
  envio de branch ou `gh pr`. A base é a branch local; onde o fluxo faria pull,
  avisa e segue.
- **Revisão fica para a publicação.** O card termina as tarefas e vai para
  `3.in_review` sem `pr_url`: card de repositório marcado em revisão e sem
  `pr_url` **é** o card com publicação pendente — não há campo próprio para isso.
  O `/review-card` e o `/complete-card` recusam esse card, explicando que falta
  publicar.
- **Publicar** é decisão do usuário, nesta ordem: criar o repositório **privado**
  no GitHub com o endereço do `origin`, enviar a `main` e as branches da pilha,
  abrir os PRs empilhados na ordem do épico (acordo `stacked-prs`, quando
  existir), gravar o `pr_url` de cada card e só então
  `git config --unset agent-obsidian.publish`. A partir daí, o fluxo normal.

## Sessões paralelas

Várias sessões podem estar abertas na mesma pasta; o `.agent_obsidian` dela tem um
`current_card` só.

- **No vault** (diretório atual = `vault_path`), o `current_card` do vault não
  escolhe card: comando de card sem argumento **pergunta qual card**, e o
  `/load-context` sem argumento roda no modo projeto. O `/start-card` continua
  gravando o `current_card` — ele só deixa de ser lido para escolher.
- **Dois cards do mesmo repositório não rodam em paralelo:** os dois resolvem
  para o mesmo clone e disputam a branch. Um de cada vez.

## Honestidade técnica

- Marcar explicitamente como não verificado o que não foi executado ou lido.
  Não descrever como "funcionando" o que não foi rodado.
- Não inventar caminho de arquivo, número de linha, nome de método ou link de PR.
  Se não foi verificado, dizer que não foi.
- Ao registrar em card, separar o que foi observado do que é hipótese.
- Resultado de teste só é reportado depois de executar **e** conferir o
  resultado: exit code (`$LASTEXITCODE`, `PIPESTATUS`, `%ERRORLEVEL%`) e linha de
  resumo. Em comando com pipe, o exit code é o do último comando do pipe.
- Falha de teste e erro de execução não são omitidos nem ignorados: dizer o que
  falhou, em qual arquivo e o que foi feito a respeito.
- Tarefa só é marcada como concluída (`- [x]`) com o resultado verificado.

## Escopo

- Fazer o que foi pedido; não expandir o escopo por conta própria.
  Melhoria adicional identificada vira sugestão ou card novo, não commit silencioso.
- Não criar arquivo (README, doc, script auxiliar) que não foi pedido.
  - **Exceção — artefato temporário de execução:** arquivo criado para viabilizar
    um comando e descartado em seguida não é "arquivo novo" no sentido desta
    regra. Mas **prefira não criar**: se o comando aceita o conteúdo inline
    (heredoc), use inline. Se for inevitável, criar fora do repositório (nunca na
    raiz do projeto) e apagar ao final.
- Arquivo fora do escopo da tarefa só é alterado com necessidade justificada ao
  usuário antes da alteração.
- Regras de código (padrões existentes, refatoração e dependências) ficam em
  `guidelines/code guidelines.md`.
