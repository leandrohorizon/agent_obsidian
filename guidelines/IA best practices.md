# Boas práticas de uso de IA por agentes

## 1. Gerenciamento de contexto

Preserve o contexto principal focado no objetivo atual e nas decisões relevantes.
O critério que fecha todas as regras desta seção está no §5: o menor contexto
suficiente.

### 1.1 O que nunca entra no contexto principal

- Conteúdo bruto de exploração: arquivo lido "para entender", log longo, saída
  completa de suíte, diff inteiro, série de screenshots.
- A mesma leitura duas vezes: arquivo já lido e não alterado, guideline já
  carregada na sessão, card em `4.done/` ou `5.archived/`, imagem já analisada.
- Reconstrução do que a sessão já concluiu: resumo já feito não é refeito a
  partir das fontes.

### 1.2 Exploração é delegada; execução é local

| Situação | Como ler |
|---|---|
| Saber como um fluxo atravessa vários arquivos ou serviços | subagente de exploração |
| Comparar alternativas com evidência de código | subagente de exploração |
| Varredura ampla (todos os usos, todos os call sites) | subagente de exploração |
| Log, saída de teste volumosa, screenshots para diagnosticar | subagente de exploração |
| Arquivo já identificado, trecho específico | leitura direta, por faixa |

**Contrato de retorno do subagente** — devolver somente isto, até ~40 linhas:

```markdown
**Conclusão:** {2 a 4 linhas}

**Evidências:**
- {arquivo}:{linha} — {o que prova}

**Riscos ou incertezas:**
- {...}

**Próximo passo sugerido:** {1 linha}
```

Proibido no retorno: conteúdo de arquivo copiado, diff, log, dump de saída de
comando, lista com mais de 20 itens. Se a execução precisar do conteúdo, ela lê o
trecho — o subagente entrega o endereço, não o material.

### 1.3 Fronteira de etapa é fronteira de contexto

Todo comando do fluxo fecha uma etapa: carregar contexto, executar, revisar,
concluir. O histórico da etapa anterior não ajuda na seguinte e é reenviado a cada
chamada.

Ao concluir a etapa, **abrir sessão nova** para a próxima, em vez de continuar no
mesmo histórico. A ponte entre as duas é o que ficou escrito no card — descrição
técnica, discussões, conhecimento adquirido —, não o histórico do chat.

### 1.4 Arquivo grande, imagem e conferência de edição

- **Arquivo acima de ~20 KB não é lido de uma vez:** mapear os headings e ler faixas.
  Um `view` inteiro em arquivo desse tamanho é truncado ou falha sem devolver nada.
- Imagem ou screenshot: ler uma vez e registrar a conclusão em texto. Cada
  leitura volta como centenas de KB de base64; reler é o maior desperdício do
  fluxo.
- Depois de editar, não reler o arquivo para conferir: o resultado da edição
  descreve a mudança, e uma busca (`grep -n`) confirma uma linha sem recarregar o
  arquivo.

### 1.5 Quem lê não é quem raciocina

Trocar o modelo da sessão inteira para economizar não funciona: o cache de prompt
é por modelo, e ao voltar para o modelo caro o contexto carregado é reprocessado
sem desconto. O ganho vem de separar papéis — um subagente barato lê e devolve o
resumo do §1.2, e só o resumo entra na sessão cara.

- Modelo próprio num comando só vem junto com leitura isolada (§1.6; no
  frontmatter, `model:` com `context: fork`). Sozinho, ele troca o modelo da
  sessão principal no turno, com o custo acima. Onde a ferramenta não tem
  leitura isolada, a regra não se aplica: o comando roda na sessão, com o
  modelo dela.
- Comando que pergunta ao usuário ou tem efeito colateral (checkout, commit,
  escrita em card ou em `.agent_obsidian`) fica na sessão principal. Quando ele
  também lê muito, a leitura vira um comando próprio com fork — é o
  `/load-context` → `/load-context-read`.
- O resumo do leitor tem formato fixo, com os campos que a sessão principal
  usa para decidir (`work_type`, `branch:`, `path`) copiados literalmente: se a
  sessão precisa reler o card para agir, a delegação não economizou nada.
- **`complexity:` no card** diz o quanto o trabalho é difícil, e a ferramenta
  traduz em modelo do subagente que executa o card (§1.7): o
  `/orchestrate-cards` usa direto; o `/work-on-card` pergunta se executa num
  subagente com esse modelo ou na própria sessão, com o modelo dela. A sessão
  nunca troca o próprio modelo — o campo só vale onde há subagente.

### 1.6 Capacidades da ferramenta e fallback

Os comandos descrevem a ação; quem executa é a ferramenta de IA em uso, e nem
toda ferramenta tem os mesmos recursos. Quatro capacidades mudam o fluxo:

| Capacidade | Usada em | Sem ela |
|---|---|---|
| Subagente (sessão separada que executa e devolve um resumo) | exploração (§1.2), `/orchestrate-cards`, `/work-on-card` com `complexity:` | executar na própria sessão |
| Subagente com modelo próprio | `complexity:` do card (§1.7) | executar com o modelo da sessão |
| Leitura isolada (`context: fork` no frontmatter do comando) | `/load-context-read`, `/board-status` | o comando roda na própria sessão e devolve o mesmo resumo |
| Agendar uma chamada futura do `/check-tasks` | `/complete-card` (passo 5), `/check-tasks` | gravar em `tasks/` e deixar o disparo com o usuário (abaixo) |

**Capacidade ausente = executar na própria sessão**, avisando numa linha
(`sem subagente nesta ferramenta: executando aqui`). O caminho com a capacidade
vem sempre primeiro; o fallback só vale onde ela falta. O resultado é o mesmo —
perde-se a economia de contexto ou o modelo escolhido —, e o resto do contrato
continua: formato do resumo, não alterar nada num comando de leitura.

**Agendador.** O agente não tem timer próprio: o que ele garante é a fila em
`tasks/`; "agendar" só existe como recurso da ferramenta ou do sistema, sempre
com aprovação explícita do usuário (nunca em silêncio).

| Opção | Roda onde | Situação |
|---|---|---|
| Automation local do VS Code (`chat.automations.enabled` ligado e Agents window) | na máquina, com o VS Code aberto e a máquina acordada | recurso do VS Code registrado na memória do projeto; qual ferramenta de IA o usa: não confirmado |
| Claude Code, Gemini CLI, Codex CLI | não confirmado | não confirmado: usar o fallback |
| **Fallback, qualquer ferramenta:** cron (Linux/macOS) ou Agendador de Tarefas (Windows) chamando a ferramenta com o `/check-tasks` | na máquina | sempre disponível; disparo manual do `/check-tasks` também vale |

Sem opção disponível: gravar em `tasks/`, avisar que o disparo ficou com o
usuário e seguir. Recurso confirmado de outra ferramenta entra na tabela.

Qual ferramenta tem qual capacidade: matriz em
`docs/agent_obsidian/investigations/universal-agent-skills.md` §2, no vault. O
que muda de uma ferramenta para outra no formato dos comandos fica no adapter
(`scripts/sync_skills.py`), não nos `commands/*.md`.

### 1.7 Complexidade do card e modelo

O card diz o quanto o trabalho é difícil, não qual modelo usar. Cada ferramenta
traduz a complexidade no modelo do subagente que executa o card.

| `complexity:` | Quando | Claude Code | Copilot, Gemini CLI, Codex CLI |
|---|---|---|---|
| `low` | mudança mecânica e bem especificada (renomear, ajustar texto, seguir um padrão já existente) | `haiku` | modelo da sessão |
| `medium` | implementação com julgamento local | `sonnet` | modelo da sessão |
| `high` | desenho que atravessa arquivos ou decisões em aberto | `opus` | modelo da sessão |

- Ordem: `low` < `medium` < `high`. Num grupo de PR do `/orchestrate-cards`,
  vale a maior do grupo, porque um subagente executa todos.
- Campo legado: `model: haiku | sonnet | opus` é lido como `low | medium | high`.
  Com os dois campos, vale `complexity:`. Os cards antigos não são migrados.
- Campo vazio → modelo da sessão. Valor fora da lista → avisar numa linha e usar
  o modelo da sessão.
- "Modelo da sessão" é o fallback do §1.6: a matriz da investigação não
  confirma escolha de modelo por subagente nessas ferramentas. Ao confirmar,
  preencher a coluna.
- A tradução do Claude Code também está nos comandos que leem o campo
  (`/work-on-card`, `/orchestrate-cards`): a escolha do modelo não depende de
  esta diretriz estar carregada na etapa.

## 2. Uso eficiente de ferramentas

- Prefira buscas específicas a buscas amplas.
    
- Limite a quantidade de resultados retornados e aprofunde a investigação progressivamente.
    
- Evite repetir chamadas de ferramentas quando os resultados anteriores ainda forem válidos.
    
- Não execute pesquisas ou análises que não contribuam diretamente para o objetivo atual.
    

## 3. Delegação de tarefas

- Delegue atividades independentes e bem delimitadas a agentes especializados.
    
- Forneça a cada agente um objetivo claro, as restrições necessárias e o formato esperado da resposta.
    
- Evite delegar tarefas simples quando o custo da coordenação for maior que o benefício.
    
- Ao receber o resultado, valide as conclusões antes de utilizá-las como fatos.
    

## 4. Preservação de informações importantes

- Não descarte requisitos, restrições, decisões, evidências ou detalhes técnicos necessários à execução.
    
- Ao resumir uma investigação, preserve referências a arquivos, linhas de código, comandos, resultados de testes e fontes relevantes.
    
- Registre decisões duradouras e descobertas importantes em documentação apropriada, em vez de depender exclusivamente do histórico da conversa.
    

## 5. Critério geral

Priorize sempre o menor contexto suficiente para executar a tarefa corretamente. Reduza ruído e redundância sem sacrificar precisão, rastreabilidade ou informações necessárias para a tomada de decisão.

## 6. Leitura enxuta de cards

Card é artefato de execução e cresce durante a vida dele: `### Discussões` e `### Descrição Técnica do que Foi Feito` acumulam entradas a cada sessão. Ler o arquivo inteiro para saber qual é a próxima ação é o maior custo de contexto do fluxo.

**Regra:** leia o card por seção, não por arquivo. Comece pelo mapa de headings e leia só as faixas que mudam a próxima ação.

| Seção | Visão padrão |
|---|---|
| Frontmatter YAML | incluir — inclui `depends_on` e `dependents` (§8) |
| `### Descrição` | incluir |
| `### Dependências` / `### Dependentes` (cards antigos) | incluir — ver §8 |
| `### Tarefas` — pendentes (`- [ ]`) | incluir |
| `### Tarefas` — concluídas (`- [x]`) | omitir por padrão; leitura opcional sob demanda |
| `### Discussões` | omitir por padrão; leitura opcional sob demanda |
| `### Descrição Técnica do que Foi Feito` | incluir — fonte principal para a IA |
| `### Conhecimento Adquirido pela IA` | incluir |

A tabela acima descreve o card `implementation`. Nos demais tipos, a seção do
entregável substitui "Descrição Técnica do que Foi Feito": "Documento Produzido"
(report), "Descobertas e Conclusões" (investigation) ou "Ferramenta e Resultado"
(experiment). "Conhecimento Adquirido pela IA" só existe em `implementation` e
`investigation`.

**Card `epic` tem um recorte próprio.** O `/orchestrate-cards` lê **apenas** a
seção de ondas (`## Ondas`) do épico — Descrição, Tarefas e Discussões são do
trabalho normal de quem cria e mantém os filhos. Ler o épico inteiro para saber a
ordem de execução é o mesmo desperdício que §6 elimina nos outros tipos.

O `pr_url` do frontmatter é a fonte única do PR — cards antigos podem ter uma seção de PRs no corpo, mas ela é redundante e não é mais criada.

**Procedimento:**

1. Mapear os headings com `grep -n '^#{2,3} '` — barato e suficiente para achar as faixas.
2. Ler frontmatter, `### Descrição` e, para dependências, seguir o §8.
3. Ler `### Tarefas` e filtrar os pendentes **dentro da faixa**, não no arquivo todo.
4. Ler `### Descrição Técnica do que Foi Feito` e `### Conhecimento Adquirido pela IA`.

**Comando determinístico.** O recorte acima é executável, e a forma manual erra:
`scripts/measure-context.py view --path {card}` imprime frontmatter, as seções que
entram e só as tarefas pendentes, com uma linha no fim dizendo o que omitiu. Preferir
o comando; a leitura manual é o fallback quando não há Python. Para reler antes de
editar, `--section {nome}` devolve a seção crua, com as tarefas concluídas.

Medido no card `Sistema de regras mais robusto`: leitura manual em faixas contíguas
consumiu 56,9 KB (64% do arquivo, incluindo 10,2 KB de `### Discussões`); o comando
devolve 36,4 KB (42%). **Faixas contíguas não são leitura enxuta** — `[1,180]`,
`[180,370]`, `[365,460]` recompõem o arquivo inteiro, com sobreposição.

**Discussões é leitura opcional.** O humano lê `### Discussões`; a IA trabalha a partir de `### Descrição Técnica do que Foi Feito`. Se o trabalho travar, ler `### Discussões` é permitido — não é o padrão.

**Tarefas concluídas também são leitura opcional.** Omitir `- [x]` é o padrão, mas ler é permitido quando o histórico de execução ajuda: entender por que uma abordagem foi abandonada, o que já foi tentado, ou se uma tarefa foi marcada como feita sem ter sido. Omitir é economia de contexto, não proibição.

**Robustez do recorte:**

- Delimite a seção por **qualquer** heading, não só pelos canônicos — cards reais têm `## Objetivo`, `## Contexto`, `## Rascunho` no meio.
- Ignore headings dentro de blocos cercados por ` ``` `. Um card do board contém `## Segredos e credenciais` dentro de um bloco ` ```markdown `; um `grep` ingênuo acha quatro seções que não existem.
- `### Dependentes` é opcional — 8 dos 24 cards do board não têm a seção.
- Ao omitir tarefas concluídas, respeite a indentação: `  - [x]` aninhado sob um `- [x]` pai não pode ser removido sozinho, senão o item pai fica órfão. Se o item pai for lido sob demanda, os filhos vêm junto.
- Nunca escreva a visão filtrada no arquivo original. O filtro é decisão de leitura, não transformação.
- Se nenhuma seção canônica for encontrada, leia o card completo e reporte — degradar para o arquivo inteiro é melhor que trabalhar com um recorte vazio.

## 7. Escrita de cards — o que não vira tarefa

`### Tarefas` registra o trabalho da tarefa. Passo que um comando do fluxo já executa não entra como tarefa.

| Passo | Comando que já executa |
|---|---|
| Rodar testes e lint da mudança | `/work-on-card` |
| Commit, push e abertura do PR | `/work-on-card`, `/review-card` |
| Mover o card entre pastas e atualizar o frontmatter | `/start-card`, `/review-card`, `/complete-card` |
| Consolidar a condensed memory | `/complete-card` |

- Registrar em vez disso o resultado: comportamento a implementar, teste que precisa
  ser **escrito** e o que ele prova, migração, rollback, documentação cujo conteúdo muda.
- Tarefa cujo efeito é verificar o que o fluxo já verifica é removida, não mantida.
- Vale ao criar card, ao refinar card e ao ajustar as tarefas de um card em andamento.

### `### Verificação Pós-Deploy` — avaliada no refinamento

A seção **nunca fica ambígua**: vazia significa "ainda não avaliado". Quem avalia
é o `/refine-card` (e, se o card nasceu sem refino, o `/review-card` antes do PR).
**Dois testes**, os dois verdadeiros para a seção valer:

1. **O projeto tem deploy:** evidência no repositório (`.github/workflows/*deploy*.yml`, `docker-compose*.yml`, `Procfile`, hook `post-receive`) ou na memória (`condensed memory/projects/{projeto}.md` e `condensed memory/features/{feature}.md`).
2. **A mudança é observável em execução:** algo muda em log, resposta de endpoint, estado de banco, agendamento ou consumo de recurso. Refactor sem mudança de comportamento, documentação e typo **não** passam.

- Os dois passam → preencher a tabela do template (`templates/card/implementation.md`), com o ponteiro para a memória que guarda as consultas.
- Algum falha → uma linha: `**Não se aplica:** {teste 1 ou 2 e por quê}`.
- Durante o `/work-on-card`, se o trabalho revelar comportamento observável que a seção não cobre, ou tornar um item obsoleto, atualizar a seção e registrar o motivo em Discussões — é documentação do próprio card.
- Card antigo com a seção vazia: o `/complete-card` avalia os dois testes ali.

### `### Discussões` é log, e log tem teto

`### Discussões` acumula uma entrada por sessão e cresce sem limite. Medição no
board: **47% de todo o conteúdo dos cards ativos está em `### Discussões`** — 52% no
card maior, 73% em outro. Como o card é o maior item de contexto do fluxo, o log é
metade do problema.

**Teto: ~15 KB (~150 linhas) por card.** Ao acrescentar entrada e o teto já estar
estourado, **compacte antes de escrever**:

- Decisão que continua valendo → **mover** para "Descrição Técnica do que Foi Feito"
  ou "Conhecimento Adquirido pela IA". Movimentar não perde rastreabilidade: o fato
  continua no card, no lugar onde é lido.
- Entradas da IA que foram substituídas por decisão posterior → fundir numa única
  entrada datada de consolidação, dizendo o que absorveu.
- **Nunca apagar entrada escrita pelo usuário.** Se a compactação precisar mexer nela,
  parar e perguntar.
- Registrar na própria entrada o que foi consolidado, para a decisão continuar
  auditável.

**Rationale:** o log serve para o humano reconstruir o caminho, e isso não exige
cada entrada de sessão em ordem cronológica. O custo é pago pela IA em toda leitura,
inclusive nas seções que ela não precisa.

## 8. Dependências do card — onde ler

Dependências e dependentes vivem no **frontmatter**, não em seção:

```yaml
depends_on:
  - "[[card-do-qual-depende]]"
dependents:
  - "[[card-que-depende-deste]]"
```

**Ordem de leitura:** `depends_on` e `dependents` primeiro. Se a propriedade não
existir ou estiver vazia, cair nas seções `### Dependências` / `### Dependentes` —
cards criados antes dessa convenção usam a seção e continuam válidos.

**Valores aceitos:** wikilink entre aspas (`"[[card]]"`), nome simples, lista YAML
ou separação por vírgula. Wikilink com alias (`[[a|b]]`) vale pelo alvo (`a`).

**Sem migração:** card antigo não é reescrito para adotar a propriedade. As duas
formas convivem; o fallback é o que sustenta isso.

**Ausência não é erro:** card sem dependência declarada é o caso comum — não
avisar e não criar propriedade vazia.

**Ruído a ignorar:** dentro das seções antigas, o blockquote do template (`>`) e
a prosa ("— o que ele fornece", "dependências externas") não são dependência de
card. Só `[[link]]` que resolve para card do board conta.

**Leitura de campo de lista:** `depends_on` e `dependents` são listas YAML. Não
use `parse_frontmatter()` para lê-las — ele casa só a linha `campo: valor` e
devolve vazio quando o valor vem nas linhas seguintes. Use
`parse_frontmatter_list()` (`commands/lib/common.sh`), que devolve um item por
linha já reduzido ao alvo do wikilink.

**O link com o épico é parentesco, não dependência de execução.** O card filho
pode declarar o épico em `depends_on` para a correlação aparecer nas duas mãos,
mas o épico não é pré-requisito do filho: ele é o contrário — só conclui quando
os filhos concluem. Tratar esse link como dependência comum cria ciclo (o filho
espera o épico, que espera o filho) e nenhum dos dois roda. Quem monta ordem de
execução ignora o link que aponta para card `work_type: epic` e usa as ondas do
épico.

**A mão autoritativa do épico é o `dependents` dele**, não o `depends_on` de cada
filho. Um épico tem muitos filhos e manter N cards atualizados é onde a
divergência nasce; a lista no próprio épico tem um lugar só para corrigir.
`depends_on` do filho apontando para o épico é opcional e, quando ausente, não é
erro.

## 9. Medição de contexto

Duas medidas, as duas verificáveis:

**Por sessão:** o resumo do comando traz uma linha
`📥 Contexto: {n} arquivos, {KB} KB — {lista}`. É o que se compara entre sessões.

**Depois do fato:** `scripts/measure-context.py`, na raiz do vault, lê o
carregamento declarado em `guidelines/conduct.md` e uma conversa exportada.

```bash
python scripts/measure-context.py budget --card "{caminho-do-card}" --lean --operational git,shell --agreements commit-language
python scripts/measure-context.py card --path "{caminho-do-card}"
python scripts/measure-context.py session --chat chat.json
```

- `budget` soma os bytes de cada perfil da tabela do `conduct.md` e compara com a
  regra antiga (pasta inteira de `guidelines/`); com `--card`, `--operational` e
  `--agreements` mostra a carga da sessão antes e depois.
- `view` imprime a leitura enxuta do card (§6) — frontmatter, seções canônicas e só
  as tarefas pendentes, com a linha do que foi omitido. `--section {nome}` devolve
  a seção crua, para reler antes de editar.
- `card` mede seção por seção o que a leitura enxuta (§6) carrega e o que omite.
- `session` conta requisições, chamadas por ferramenta, tokens de prompt por
  requisição e leituras repetidas por arquivo.

Ao mudar carregamento de contexto, registrar antes e depois com essas duas
saídas. Estimativa de cabeça não substitui a medição.

## 10. Sobreposição de arquivo entre cards

Dois cards que editam o mesmo arquivo **não devem rodar em paralelo**. Worktree isola a
working tree durante o trabalho e não faz nada contra o conflito no merge: o
segundo PR nasce de uma base que não tem o primeiro, e o merge conflita.

- **Como saber:** o card pode declarar `## Arquivos` com os caminhos que pretende
  tocar. Sem declaração, inferir do texto — caminho de arquivo, nome de
  blueprint, tabela, endpoint, componente.
- **Arquivo de estrutura compartilhada quase sempre colide:** `__init__.py` do
  app que registra blueprints, `schema.sql`, `Makefile`, `requirements.txt`,
  `conftest.py`. Tratar como colisão mesmo quando os cards não se citam.
- **Colisão se resolve de três formas:** os cards vão para o **mesmo PR** (e
  rodam em sequência no mesmo worktree), ficam em **ondas diferentes**, ou o
  usuário **aceita a colisão** e os grupos rodam em paralelo, com o conflito
  resolvido no merge do segundo PR. As duas primeiras evitam o conflito e são a
  recomendação; a terceira existe porque evitar o conflito pode custar mais que
  resolvê-lo (uma onda a mais, um PR grande demais para revisar).
- **Quem decide é o usuário**, nunca o agente — review é o passo caro do fluxo e
  um PR por card multiplica o custo. O comando propõe a partir das colisões e
  pergunta; colisão sem decisão não executa, mas também não encerra o comando
  sem perguntar.
- **A decisão fica registrada no épico**, em `## Ondas`, para a próxima execução
  não perguntar de novo: o agrupamento em `**PR …**`, a onda em que o card ficou,
  ou uma linha `**Colisão aceita:**` com os arquivos aceitos (formato em
  `templates/card/epic.md`). Sem épico (modo lote), a decisão vale só para a
  execução corrente.
- **Colisão descoberta durante a execução não vira escolha do agente:** o
  orquestrador para o grupo e reporta. Reagrupar por conta própria muda o que o
  usuário confirmou.
