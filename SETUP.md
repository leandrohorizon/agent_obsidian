# Setup - Integração Obsidian + ferramenta de agente de IA

Este documento explica como configurar a integração entre seu vault Obsidian e a ferramenta de agente de IA que você usa (qualquer uma compatível com Agent Skills: Claude Code, Copilot, Gemini CLI, Codex…) para gerenciar tarefas através de comandos globais.

## Pré-requisitos

- Uma ferramenta de agente compatível com Agent Skills instalada (Claude Code, Copilot, Gemini CLI, Codex…)
- Git instalado
- GitHub CLI (`gh`) instalado (opcional, para criar PRs automaticamente)
- Shell: bash, zsh ou PowerShell (Windows)

## Instalação

Rode o instalador na raiz do vault, com Git, Python e Node 20+ no PATH:

```bash
./install.sh --dry-run   # Linux/macOS: só mostra o plano
./install.sh             # instala ou atualiza
.\install.ps1            # Windows
```

`--yes` aceita a gravação de `OBSIDIAN_VAULT_PATH` a checagem de nomes e as instruções gerais sem perguntar. Numa só
execução (`scripts/install.py`), em ordem:

1. atualiza o vault com `git pull --ff-only`, só na branch default e com a árvore limpa (senão pula com aviso);
2. confere `OBSIDIAN_VAULT_PATH` e, se faltar ou divergir, grava de forma permanente depois de confirmar (`setx` ou registro do usuário no Windows, `.bashrc`/`.zshrc` no POSIX);
3. instala as skills (passo 2 abaixo);
4. clona `dashboard-agent-obsidian` ao lado do vault se faltar, compila **sempre `origin/main`** numa worktree temporária (sem tocar no clone nem na branch dele) e copia só `main.js`, `manifest.json` e `styles.css` para `.obsidian/plugins/dashboard-agent-obsidian/` (o `data.json` fica intacto);
5. habilita o plugin em `.obsidian/community-plugins.json`, sem apagar os outros;
6. indexa os projetos (passo 3 abaixo);
7. liga, depois de confirmar, a checagem de nomes pessoais nos commits do vault (passo 4 abaixo);
8. mostra o trecho das instruções gerais e, depois de confirmar, grava nas ferramentas de IA encontradas (passo 5 abaixo).

No fim há um resumo (feito, pulado, falhou) e o aviso para recarregar o Obsidian.
Cada passo pode ser repetido sem efeito colateral. Os passos manuais a seguir
ficam como referência e para quem quer instalar só uma parte.

### 1. Configurar variável de ambiente (manual)

Adicione a seguinte linha ao seu arquivo de configuração do shell:

**Para zsh (macOS padrão):**
```bash
echo 'export OBSIDIAN_VAULT_PATH="/Users/user/workspace/obisidian/agent_obsidian"' >> ~/.zshrc
source ~/.zshrc
```

**Para bash:**
```bash
echo 'export OBSIDIAN_VAULT_PATH="/Users/user/workspace/obisidian/agent_obsidian"' >> ~/.bashrc
source ~/.bashrc
```

**Para PowerShell (Windows):**
```powershell
# Definir permanentemente (persiste entre sessões)
setx OBSIDIAN_VAULT_PATH "C:\Users\seu-usuario\workspace\agent_obsidian"

# Definir na sessão atual (necessário após setx para uso imediato)
$env:OBSIDIAN_VAULT_PATH = "C:\Users\seu-usuario\workspace\agent_obsidian"
```

> **Nota:** No Windows, `setx` define a variável permanentemente, mas só afeta **novas** sessões de terminal. Use o comando `$env:...` na sessão atual para que funcione imediatamente.

### 2. Instalar os comandos como skills

Na raiz do vault, com Python no PATH:

```bash
./sync-commands.sh          # Linux/macOS
.\sync-commands.ps1         # Windows
```

O sync (`scripts/sync_skills.py`) publica cada comando de `commands/` como
Agent Skill (`{nome}/SKILL.md`) nas pastas que cada agente lê:

| Agente | Pasta | Como invocar |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `/board-status` |
| Copilot (VS Code) | `~/.copilot/skills/` | `/board-status` |
| Gemini CLI e Codex | `~/.agents/skills/` | Gemini: `/board-status`; Codex: `$board-status` ou `/skills` |

Um alvo só: `./sync-commands.sh claude` (ou `copilot`, `agents`). Para validar
sem tocar no que está instalado, aponte `AGENT_OBSIDIAN_SYNC_HOME` para uma
pasta temporária.

Verifique:

```bash
ls ~/.claude/skills/
```

Você deve ver uma pasta por comando (`board-status/`, `start-card/`,
`work-on-card/`…), cada uma com um `SKILL.md`.

### 3. Indexar os projetos locais

Os comandos acham o clone e a memória de um card pelo `repo:` dele, por meio do
índice `condensed memory/projects/index.json`. Gere o índice na raiz do vault:

```bash
python scripts/index_projects.py --root ~/workspace   # pasta onde ficam os clones
python scripts/index_projects.py                      # ou: raízes do plugin dashboard-agent-obsidian
```

Projeto clonado depois numa das raízes do plugin entra sozinho: quando o `repo:`
de um card não está no índice, os comandos reindexam e tentam de novo. Rode à mão
quando usar `--root` sem o plugin ou quando o clone ficar fora das raízes. Formato
e regras em `condensed memory/README.md` §Índice de projetos.

### 4. Barrar nomes pessoais nos commits do vault (opcional)

Para quem altera o agent_obsidian: os arquivos versionados são públicos e não
citam projetos pessoais. Com a checagem ligada, o Git recusa o commit que traga um
nome do índice de projetos nas linhas novas, nos caminhos, na branch ou na
mensagem, qualquer que seja a ferramenta usada:

```bash
python scripts/check_public_names.py --install-hooks          # só neste clone; não altera hook seu que já exista
python scripts/check_public_names.py --stdin < descricao.md   # texto de PR, que o Git não confere
```

Apelidos e exceções ficam em `condensed memory/projects/private-names.json`, que é
local e não vai para o Git:

```json
{"aliases": ["nome do app"], "exceptions": ["palavra comum"]}
```

Sem o índice (clone novo), a checagem avisa e deixa o commit seguir.

### 5. Fazer as regras valerem em qualquer pasta (opcional)

O `AGENTS.md` do vault só é lido em conversa aberta na pasta do vault. Para a IA
consultar as memórias e criar cards também na pasta de outro projeto, um trecho
curto entra no arquivo de instruções gerais de cada ferramenta:

| Ferramenta | Arquivo |
|---|---|
| Claude Code | `~/.claude/CLAUDE.md` |
| Copilot (terminal e VS Code) | `~/.copilot/copilot-instructions.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` |
| Codex | `~/.codex/AGENTS.md` (ou a pasta de `CODEX_HOME`) |

```bash
python scripts/global_instructions.py --show      # só mostra o trecho e os arquivos
python scripts/global_instructions.py --install   # grava ou atualiza
python scripts/global_instructions.py --remove    # tira o trecho
```

Só entra nas ferramentas já usadas na máquina, e só o que está entre os marcadores
`agent-obsidian` é alterado. Outra ferramenta com arquivo de instruções gerais: cole
nele a saída de `--show`. Mudou a pasta do vault: rode `--install` de novo.

### 6. Testar configuração

Em qualquer projeto, abra a sua ferramenta e rode o comando `board-status`:

| Ferramenta | Como abrir e invocar | Documentação |
|---|---|---|
| Claude Code | `claude`, depois `/board-status` | https://docs.claude.com/en/docs/claude-code/skills |
| Copilot (VS Code) | chat do agente, depois `/board-status` | https://code.visualstudio.com/docs/copilot/customization/agent-skills |
| Gemini CLI | `gemini`, depois `/board-status` | https://geminicli.com/docs/cli/skills/ |
| Codex | `codex`, depois `$board-status` (ou `/skills`) | https://developers.openai.com/codex/skills |

Se estiver configurado corretamente, você verá o status do seu board Obsidian.

### 7. Migrar de uma instalação antiga

Versões anteriores do sync gravavam em `~/.claude/commands/`, em
`~/.gemini/commands/*.toml` e em `~/.agent_obsidian/skills/`, e o `SETUP.md`
mandava declarar essa última em `chat.agentSkillsLocations`. Agora:

- O Copilot lê o padrão `~/.copilot/skills/`, que o sync atualiza. **Tire**
  `${userHome}/.agent_obsidian/skills` de `chat.agentSkillsLocations` no
  `settings.json` do usuário, se estiver lá, e não apague `~/.copilot/skills/`.
- Ao encontrar cópias no formato antigo, o sync lista os arquivos e pergunta
  antes de apagar. Só entram na lista os nomes dos comandos do vault; comandos
  e skills de outras origens ficam. Sem terminal para perguntar, ele mantém os
  arquivos; `--remove-legacy` confirma sem perguntar.
- Comandos aposentados (`get-vault-path`, `detect-project`, `resolve-card`,
  `init-agent-state`) e o `lib/` gerado saem das pastas de skills sem pergunta.

Recarregue a janela do VS Code e confirme que cada skill do Agent Obsidian
aparece **uma vez** no `/`.

## Comandos Disponíveis

### `/board-status`
Mostra o status atual do board com quantidade de cards em cada estágio.

**Uso:**
```
/board-status
```

### `/start-card <nome>`
Inicia trabalho em um card, movendo para "in_progress"; só implementação cria branch git.

**Uso:**
```
cd ~/meu-projeto
/start-card "card-exemplo"
```

**O que faz:**
- Move card de `1.not_started/` → `2.in_progress/`
- Para implementação, detecta repositório Git, pergunta sobre a branch base, faz `git pull` e cria `feature/nome-do-card`
- Para relatório e investigação, não troca branch, faz pull ou cria branch; mantém `branch:` vazio
- Para experimento, não executa nenhum comando Git e mantém `repo:` e `branch:` vazios
- Atualiza o frontmatter conforme o tipo de trabalho

### `/work-on-card <nome>`
Trabalha nas tarefas do card, com contexto completo (guidelines + condensed memory + dependências).

**Uso:**
```
/work-on-card "card-exemplo"
```

**O que faz:**
- Lê o card pela leitura enxuta
- Carrega as diretrizes da etapa (`conduct.md` §carregamento seletivo): conduta, boas práticas de IA, tipo do card, código e commit só nos passos que precisam delas
- Carrega a memória de projeto e, quando aplicável, a de feature; `/work-on-card` também carrega a memória operacional
- Lê cards dependentes mencionados em `[[links]]`
- Executa tarefas pendentes `- [ ]`
- Marca tarefas como completas `- [x]`
- Documenta decisões e conhecimento no card
- Em cards `implementation`, faz commits por unidade lógica (`guidelines/commit guidelines.md`)
- Relatórios produzem documentos em `docs/{projeto}/reports/` no vault sem alterar código
- Investigações tratam o código do projeto como somente leitura e podem produzir documentos em `docs/{projeto}/investigations/`
- Experimentos criam ferramentas pequenas na pasta de trabalho atual; testes são opcionais, não usam Git nem escrevem na memória

### `/review-card <nome>`
Prepara card para revisão, move para "in_review" e auxilia na criação de PR.
Aplica-se somente a cards de implementação; relatórios, investigações e experimentos são concluídos diretamente.

**Uso:**
```
/review-card "card-exemplo"
```

**O que faz:**
- Valida se todas as tarefas foram completadas
- Verifica se documentação está completa
- Mostra `git status` e `git diff`
- Sugere commit se necessário
- Oferece criar PR com `gh pr create`
- Atualiza card com link do PR
- Move card de `2.in_progress/` → `3.in_review/`

### `/review-pr <pr>`
Revisa um PR recebido usando as guidelines do vault e as memórias do projeto, citando a regra por trás de cada achado — e mantém um card do board sincronizado com o ciclo de vida do PR.

**Uso:**
```
/review-pr 123
/review-pr https://github.com/org/repo/pull/123
```

**O que faz:**
- Lê o PR com `gh pr view` e recorta o diff com `gh pr diff --name-only`, lendo arquivo por arquivo
- Carrega a memória do repositório, quando existir, e o conjunto de diretrizes da etapa (não a pasta `guidelines/` inteira)
- Garante um card para o PR: localiza pelo `pr_url` ou cria (`work_type: implementation`), registrando `pr_author` (autor), `owner:` (o autor, só se o card ainda não tem dono), `origin: user` e `feature:`
- Entrega achados com arquivo, linha, severidade e a regra citada; sugestão sem regra fica em seção separada
- Confere se o código entrega o que a descrição do PR (e a do card, quando ele já existia) promete: cada promessa sai como entregue, parcial, ausente ou não verificável, com arquivo e linha, e as mudanças que a descrição não cita são listadas à parte
- Declara convenção desconhecida quando o repositório não tem memória e revisa só pela API quando não há clone
- Sincroniza o card com o estado do PR: aberto → `3.in_review`; draft não move; fechado sem merge → `5.archived`; mergeado → encaminha para `/complete-card`
- Ao final, pergunta o que fazer com a revisão no PR: não comentar, comentar como rascunho (revisão pendente, só você vê até enviar) ou comentar já publicando. Nunca aprova nem pede mudança

### `/complete-card <nome>`
Finaliza um card, movendo para "done" e garantindo documentação completa.

**Uso:**
```
/complete-card "card-exemplo"
```

**O que faz:**
- Valida completude do card
- Para implementação, verifica se PR foi merged
- Adiciona timestamps de conclusão
- Move implementação de `3.in_review/` e relatório/investigação/experimento de `2.in_progress/` para `4.done/`
- Só para implementação, volta para a branch default, faz pull e tenta apagar a branch local
- Consolida memória automaticamente para implementação; nunca para relatório ou experimento; pede confirmação para investigação

### `/condense-memory`
Consolida implementações elegíveis em `4.done`; relatórios e experimentos nunca são incluídos e investigações precisam ser nomeadas explicitamente.

**Uso:**
```
/condense-memory
```

**O que faz:**
- Processa implementações pendentes em `4.done/`; não consolida relatórios nem experimentos
- Investigações só são processadas quando nomeadas explicitamente
- Extrai conhecimento das seções:
  - "Conhecimento Adquirido pela IA"
  - "Discussões"
  - "Descrição Técnica" (implementation) ou "Descobertas e Conclusões" (investigation)
- Roteia cada item para o eixo adequado:
  - Projeto: arquitetura, padrões e convenções, ferramentas, configuração e aprendizados
  - Feature: fluxo ponta a ponta, contratos entre serviços, regras de negócio e edge cases
- Atualiza `condensed memory/projects/{projeto}.md` e, quando aplicável, `condensed memory/features/{feature}.md`
- Marca cards como processados

## Fluxo de Trabalho Típico

### Relatório ou investigação sem Git

Crie o card com `work_type: report` ou `work_type: investigation` e inicie com
`/start-card`. O card vai de `2.in_progress/` diretamente para `4.done/` via
`/complete-card`, sem branch, commit, PR ou revisão em `3.in_review/`.
Relatórios ficam em `docs/{projeto}/reports/`; documentos de investigação são
opcionais em `docs/{projeto}/investigations/`, ambos no vault. A investigação
só é consolidada em memória após confirmação; relatórios nunca são consolidados.

### Experimento com ferramenta isolada

Crie o card com `work_type: experiment`, entre na pasta de trabalho do
experimento e use `/start-card`. O fluxo não executa nenhum comando Git. Crie e
valide a ferramenta nessa pasta; testes automatizados são opcionais. Use
`/complete-card` para concluir diretamente em `4.done`. Os arquivos permanecem
na pasta até limpeza manual e nunca são enviados para condensed memory.

```bash
# 1. Ver o que tem para fazer
/board-status

# 2. Ir para o projeto e iniciar card
cd ~/projetos/projeto-a
/start-card "card-exemplo"
# → Move para 2.in_progress sem checkout, pull ou branch

# 3. Trabalhar nas tarefas (pode executar múltiplas vezes)
/work-on-card "card-exemplo"
# → Relatório: salva em docs/{projeto}/reports/ no vault
# → Investigação: registra descobertas no card e pode salvar documento no vault

# 4. Quando terminar, concluir diretamente
/complete-card "card-exemplo"
# → Move de 2.in_progress para 4.done sem Git
# → Relatório nunca consolida memória; investigação pede confirmação
```

## Estrutura do Vault

```
$OBSIDIAN_VAULT_PATH/
├── board/
│   ├── 0.backlog/        # Ideias cruas (não refinadas/priorizadas)
│   ├── 1.not_started/    # Cards refinados aguardando início
│   ├── 2.in_progress/    # Cards em desenvolvimento
│   ├── 3.in_review/      # Cards aguardando review/merge
│   ├── 4.done/           # Cards finalizados
│   └── 5.archived/       # Cards antigos/cancelados
├── templates/
│   └── card/
│       ├── implementation.md
│       ├── report.md
│       ├── investigation.md
│       └── experiment.md
├── guidelines/           # Diretrizes do agente (carregadas por etapa, ver conduct.md)
│   ├── conduct.md           # Regras de conduta do agente (precedência)
│   ├── code guidelines.md   # Padrões de desenvolvimento
│   ├── commit guidelines.md # Composição do histórico de commits
│   ├── IA best practices.md # Boas práticas de uso de IA por agentes
│   └── card work types.md   # Comportamento e ciclo de vida por work_type
├── docs/                 # Documentação de projeto (PDFs, specs)
├── scripts/
│   └── measure-context.py  # Mede custo de contexto: perfis, seções do card, sessão
└── condensed memory/     # Conhecimento em três eixos
    ├── README.md         # Especificação do formato (versionada)
    ├── projects/         # Memória por repositório (arquivo plano)
    │   ├── .gitkeep      # Mantém a pasta no clone (conteúdo é local)
    │   ├── projeto-a.md
    │   └── projeto-b.md
    ├── features/         # Memória por feature (atravessa repos)
    │   ├── .gitkeep
    │   └── feature-x.md
    └── operational/      # Memória de execução (falhou → funcionou)
        ├── .gitkeep
        └── {area}.md     # Local — git, github, shell, vscode
```

Só `condensed memory/README.md` é versionado como conteúdo. O que está em
`projects/`, `features/` e `operational/` é local, como os cards — cada máquina
constrói o seu. As três pastas existem no clone pelo `.gitkeep`; sem ele não
apareceriam, porque nenhum arquivo de conteúdo é versionado.

Na memória operacional, um arquivo por área, teto de ~40 linhas cada, criado na
primeira entrada que precisar dele. O nome do arquivo é a ferramenta concreta
(`git`, `github`, `shell`, `vscode`), não uma categoria.

## Arquivo de Estado `.agent_obsidian`

O sistema cria automaticamente um arquivo `.agent_obsidian` na **raiz de cada projeto** para rastrear qual card está ativo.

### Localização

O arquivo fica na raiz do seu projeto (não no vault):

```
/workspace/projeto-a/             (seu projeto)
├── .git/
├── .agent_obsidian               ← arquivo de estado (nunca commitado)
└── app/
```

### Estrutura

```json
{
  "version": "2.0",
  "vault_path": "/Users/you/workspace/obsidian/vault",
  "guidelines_path": "/Users/you/workspace/obsidian/vault/guidelines",
  "condensed_memory_path": "/Users/you/workspace/obsidian/vault/condensed memory/projects/projeto-a.md",
  "current_card": {
    "name": "card-exemplo",
    "path": "/Users/you/workspace/obsidian/vault/board/2.in_progress/card-exemplo.md"
  }
}
```

Quando não há card ativo:

```json
{
  "version": "2.0",
  "vault_path": "/Users/you/workspace/obsidian/vault",
  "guidelines_path": "/Users/you/workspace/obsidian/vault/guidelines",
  "condensed_memory_path": "/Users/you/workspace/obsidian/vault/condensed memory/projects/projeto-a.md",
  "current_card": null
}
```

### Criação Automática

O arquivo é criado automaticamente quando você usa qualquer comando:
- `/start-card` cria e registra o card iniciado
- `/work-on-card` cria se não existir
- `/complete-card` limpa o `current_card` (seta para `null`)

### Benefícios

1. **Comandos sem argumentos:** Após `/start-card`, você pode usar `/work-on-card` sem passar o nome do card
2. **Múltiplos projetos:** Cada projeto tem seu próprio estado independente
3. **Zero configuração manual:** Tudo é gerenciado automaticamente pela IA

### Importante

- Nunca commite o `.agent_obsidian` — é estado local da máquina (regra em `guidelines/conduct.md`)
- Não edite manualmente o arquivo (deixe a IA gerenciar)
- Se corrompido, será recriado automaticamente

## Troubleshooting

### Erro: "OBSIDIAN_VAULT_PATH não definida"
Execute:
```bash
echo $OBSIDIAN_VAULT_PATH
```
Se estiver vazio, verifique se adicionou ao arquivo correto (~/.zshrc ou ~/.bashrc) e executou `source`.

### Erro: "Card não encontrado"
- Verifique o nome exato do card (sem .md)
- Use `/board-status` para listar cards disponíveis
- O card pode estar em outro estágio do board

### Erro: "Não está em um repositório git"
Os cards de implementação exigem um repositório git para iniciar e revisar. Cards `report` e `investigation` não exigem Git; `experiment` não executa nenhum comando Git.

## Dicas

1. **Use tab completion**: Os nomes dos cards podem ter espaços, use aspas
2. **Commits por unidade lógica**: `/work-on-card` compõe o histórico conforme `guidelines/commit guidelines.md`, somente em cards `implementation`; experimentos nunca executam Git
3. **Contexto automático**: Cada comando carrega o conjunto de diretrizes da sua etapa (`guidelines/conduct.md` §"Carregamento de `guidelines/` — seletivo") e o condensed memory; o custo é medido com `scripts/measure-context.py`
4. **Dependências**: Use as propriedades `depends_on` e `dependents` com `[[nome-do-card]]` para referenciar cards relacionados (`guidelines/IA best practices.md` §8)
5. **Documentação**: Registre descobertas reutilizáveis de implementações/investigações; relatórios e experimentos não geram consolidação de memória

## Dashboard (opcional)

O fluxo funciona inteiro por comandos. Se quiser uma visão do board dentro do
Obsidian — Kanban por pasta, lista com filtros e painel do `current_card` de cada
projeto — existe um plugin à parte, em repositório próprio:
[dashboard-agent-obsidian](https://github.com/leandrohorizon/dashboard-agent-obsidian).

Instalação, configuração e desenvolvimento estão no README de lá. Este vault não
versiona o plugin; `.obsidian/plugins/dashboard-agent-obsidian/` guarda só o
artefato instalado, local como qualquer outro plugin do Obsidian.

## Próximos Passos

1. Execute `/board-status` para ver seus cards
2. Escolha um card de `1.not_started/` (ou refine um de `0.backlog/` com `/refine-card`)
3. Use `/start-card` para começar
4. Use `/work-on-card` quantas vezes precisar
5. Para implementação, finalize com `/review-card` e `/complete-card`; para relatório/investigação, use `/complete-card` diretamente
6. Periodicamente execute `/condense-memory`

> Para trabalhar em **todos** os cards de `1.not_started/` de uma vez, use
> `/orchestrate-cards` — ele roda um subagente por card e abre cada PR em draft.
> Num épico, ele roda uma onda por vez e pergunta se a onda seguinte espera o
> merge ou empilha sobre a anterior. Em repositório ainda não publicado
> (`git config agent-obsidian.publish pending`), empilha sempre e só faz
> commits locais, sem envio nem PR.

---

Para mais informações, veja a documentação de skills da sua ferramenta (links na seção de teste da configuração).
