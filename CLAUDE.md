# Agent Obsidian - Task Management System

This repository implements a comprehensive task management system that integrates Obsidian with Claude Code through custom slash commands, enabling AI-assisted project management with knowledge consolidation.

## Architecture Overview

### Multi-Project State Management

This system uses a **distributed state architecture** with centralized knowledge:

```
~/workspace/
├── obsidian/user/              # Centralized vault (this repo)
│   ├── board/                    # Kanban board (all projects)
│   ├── condensed memory/         # Knowledge bases in four axes
│   │   ├── README.md             # Format spec (versioned)
│   │   ├── projects/             # Per-repository memory (.gitkeep)
│   │   ├── features/             # Per-feature memory (.gitkeep)
│   │   ├── operational/          # Execution memory (.gitkeep)
│   │   └── agreements/           # Working agreements declared by the user (.gitkeep)
│   ├── commands/                 # Slash command definitions
│   ├── guidelines/               # Agent directives (loaded per stage)
│   │   ├── conduct.md            # Agent behavior rules (precedence)
│   │   ├── code guidelines.md    # Development standards
│   │   ├── commit guidelines.md  # Commit history composition
│   │   ├── IA best practices.md  # AI context and tooling practices
│   │   └── card work types.md    # Work-type behavior and lifecycle
│   ├── tasks/                    # Dated post-deploy checks (.gitkeep, local content)
│   └── docs/                     # Project documentation (PDFs, specs)
│
├── project-example/           # Project 1
│   └── .agent_obsidian          # State: current card for this project
│
└── project-ecommerce/            # Project 2
    └── .agent_obsidian          # State: current card for this project
```

**Key Architectural Decisions:**

- **Centralized Vault:** Single Obsidian vault stores all cards and knowledge across projects
- **Distributed State:** Each project has its own `.agent_obsidian` file tracking current work
- **Working Agreements:** What the user declares as their way of working ("always do X") is recorded in `condensed memory/agreements/` and read by every command; precedence is `conduct.md` > explicit request > agreement > other guidelines
- **Two-Axis Knowledge:** Completed cards route knowledge to project memory (repo-specific) and feature memory (crosses repositories)
- **Zero Configuration:** State files auto-created on first command use

### The `.agent_obsidian` State File

**Location:** Root of each project (NOT in the vault)

**Purpose:** Tracks active card and vault location for the current project

**Structure:**
```json
{
  "version": "2.0",
  "vault_path": "/Users/user/workspace/obsidian/user",
  "guidelines_path": "/Users/user/workspace/obsidian/user/guidelines",
  "condensed_memory_path": "/Users/user/workspace/obsidian/user/condensed memory/projects/agent_obsidian.md",
  "current_card": {
    "name": "card-name",
    "path": "/absolute/path/to/board/2.in_progress/card.md"
  }
}
```

**Version 2.0 (two-axis model):**
- `guidelines_path` points to the **folder** `guidelines/`, not to individual files — the folder is the source, and `conduct.md` §"Carregamento de `guidelines/` — seletivo" decides which file each stage loads; a new directive is registered in that table, not in state
- `condensed_memory_path` points to `condensed memory/projects/{projeto}.md`
- The feature memory path is NOT stored in state — it's derived from the card's `feature:` field at load time via `get_feature_memory_path()`
- Migration: if an existing valid state has `version` < 2.0, `scripts/init_agent_state.py` rewrites `condensed_memory_path` to the new layout (instead of keeping the old path)
- Migration: `scripts/init_agent_state.py` also rewrites `guidelines_path` to the canonical folder and drops the obsolete per-file keys (`code_guidelines_path`, `conduct_path`); `validate_agent_state()` in `commands/lib/common.sh` delegates to it

**Lifecycle:**
- Created automatically by any command if missing
- Updated when card starts (`/start-card`) - stores current_card
- Cleared when card completes (`/complete-card`) - sets current_card to null
- Preserved during review (`/review-card`) - card still active

**Benefits:**
- Commands work without arguments when card is active
- Direct path access eliminates file searches (performance optimization)
- No manual configuration needed
- Never committed: keeping it out of version control is a conduct rule, not a `.gitignore` entry

### Kanban Board Structure

Cards flow through states represented as folders:

```
board/
├── 0.backlog/        # Raw ideas - not refined or prioritized yet
├── 1.not_started/    # Refined cards waiting to start
├── 2.in_progress/    # Active work - one card per project typically
├── 3.in_review/      # Code review - PR created, awaiting approval
├── 4.done/           # Completed - source for condensed memory
└── 5.archived/       # Old or cancelled cards
```

**Card flow:** `0.backlog` (raw idea) → `/refine-card` → `1.not_started` (refined) → `/start-card` → `2.in_progress` → `/review-card` → `3.in_review` → `/complete-card` → `4.done`

Reports and investigations skip Git setup and review: `/start-card` moves them
to `2.in_progress`, then `/complete-card` moves them directly to `4.done`.
Experiments never run Git commands and follow the same direct completion path.
Epics follow the same direct path and only complete when every card of their
waves is in `4.done`.

**Card Metadata (YAML Frontmatter):**
```yaml
---
repo: git@github.com:org/project.git
branch: feature/card-name
work_type: implementation
status: In Progress
created: 2026-01-15
started: 2026-01-16
reviewed: 2026-01-17  # Added when moved to review
completed: 2026-01-18  # Added when moved to done
pr_url: https://github.com/org/project/pull/123
pr_status: Merged
modelo: sonnet  # Optional: model of the /orchestrate-cards subagent (haiku | sonnet | opus)
---
```

### Card Work Types

`work_type` accepts `implementation`, `report`, `investigation`, `experiment` or
`epic`. A card without this field keeps the implementation workflow; an unknown
value is an explicit error with no side effects. Each type may run only the
actions listed in its allowlist in `guidelines/card work types.md`.

| Type | Git and code | Deliverable and completion |
|---|---|---|
| `implementation` | Existing branch, commit and PR flow | Code changes; finish through review and merge; memory consolidation remains automatic |
| `report` | No branch, commit or project-code changes | Required report in `docs/{project}/reports/` in the central vault; complete directly from `2.in_progress` to `4.done`; never consolidate memory |
| `investigation` | No branch, commit or project-code changes | Findings and references in the card; optional document in `docs/{project}/investigations/`; complete directly; ask before memory consolidation |
| `experiment` | Never run Git commands | Small tools in the current work folder; tests optional; complete directly; never consolidate memory |
| `epic` | No Git command, branch or PR; `repo:` and `branch:` stay empty | Coordination card: scopes the children, keeps their `depends_on`/`dependents` and the `## Ondas` plan; complete directly when every card of the waves is in `4.done`; never consolidate memory |

`{project}` is the normalized project directory name. A discovery that requires
code creates a separate related `implementation` card. `3.in_review` remains for
implementation only; `/orchestrate-cards` runs implementation cards, and an epic
is only the source of order for them. The full contract is in
`guidelines/card work types.md`.
Experiment files remain in the current folder until manually removed.

An epic owns the plan that `/orchestrate-cards` consumes: inside `## Ondas` (format
in `templates/card/epic.md`), each `### Onda {N}` is a wave and each `**PR {nome}**`
block inside it is a **PR group** — the cards below it become a single PR, executed
in sequence on one worktree. A card without an enclosing `**PR …**` block is a
group of one. The epic's `dependents` is the authoritative list: every card there
must appear in the plan and vice versa; divergence aborts execution.

Implementation cards whose project has a deploy **and** whose change is
observable at runtime also go through post-deploy verification inside
`/complete-card` (see "Post-Deploy Verification"). The other types never verify
the environment.

### Card Structure

Every card follows this template. Dependencies are frontmatter properties
(`depends_on` / `dependents`), not sections; the sections below them are legacy
and still readable:

```markdown
---
depends_on:
  - "[[other-card-name]]"
dependents:
  - "[[card-that-depends-on-this]]"
---

## Descrição
Brief description of what needs to be done and why

## Tarefas
- [ ] Specific actionable task 1
- [ ] Specific actionable task 2
- [ ] Write tests
- [ ] Update documentation

## Discussões
#### 2026-01-15 14:30
Discussion notes, decisions made, trade-offs considered

## PRs
- [PR #123 - Title](url) - Status: Open/Merged

## Descrição Técnica do que Foi Feito
Technical details of the implementation

## Conhecimento Adquirido pela IA
Business rules, patterns identified, gotchas, insights
(This section feeds into condensed memory)
```

### Post-Deploy Verification

A card can carry checks that only make sense **after the solution is deployed**:
logs, database state, metrics, real behavior. They live in
`### Verificação Pós-Deploy` in the card, **outside** `### Tarefas`, because
`/complete-card` requires every task to be `- [x]` and a verification may
legitimately fail without the card being unfinished.

**Two combined tests decide whether the section applies.** Both must hold:

1. **The project has a deploy** — evidence in the repository
   (`.github/workflows/*deploy*.yml`, `docker-compose*.yml`, `Procfile`,
   `post-receive` hook) or in project/feature memory.
2. **The change is observable at runtime** — something changes in a log, endpoint
   response, database state, schedule or resource usage. A behavior-preserving
   refactor, documentation or typo fails this test.

When either test fails, the section stays empty and `/complete-card` skips it.

Each row has four columns: where to look / what is expected / observation window /
failure criterion. The **query itself is not duplicated**: the card points to the
memory that already records it (e.g. `condensed memory/features/deploy-n8n.md`,
"Validação de memória pós-deploy (três sinais)" and "Retenção de imagens e rollback").

**Two clocks, not one:**

| Kind | Where it runs | When |
|---|---|---|
| Immediate — log right after deploy, uptime, healthcheck, database state | inside `/complete-card`, before `4.done` | same session |
| With a deadline — "check in 24h" | file in `tasks/`, read back by `/check-tasks` | later session |

A failure **never blocks** completion: it suggests a correction card and goes into
"Conhecimento Adquirido pela IA", which is what `/condense-memory` reads. There is
no "awaiting verification" state on the board — verification is synchronous inside
`/complete-card`, and only the deadline leaves the card.

Waiting for the deploy has a bounded window. If the window closes without a deploy,
`/complete-card` **does not complete**: no frontmatter update, no move, no state
clear, no Git, no memory — the user calls it again later. Merge and deploy are not
the same event, so the merge timestamp proves nothing.

**Reading the environment:** invoking `/complete-card` **is** the explicit request
required by `conduct.md` §Ambientes, limited to (a) read-only queries, (b) only the
ones declared in the card section, (c) anything outside the list or that writes
stops and asks. `/check-tasks` follows the same rule.

**The four paths:**

| Case | Expected behavior |
|---|---|
| Card without deploy, or change not observable | No new step: the section is skipped and the reason appears in the summary |
| Immediate verification fails | Card completes; correction card suggested; failure recorded in "Conhecimento Adquirido" |
| Verification with a deadline | File written to `tasks/`; card completes; automation offered, never created silently |
| Deploy has not run when the window closes | Card is **not** completed; the command stops and asks the user to call it again |

**`tasks/` is outside the board on purpose.** It is a queue of dated checks, not
card state. Content is local, like the cards: `.gitignore` keeps only
`tasks/.gitkeep`. File format: `templates/tasks/verificacao-pos-deploy.md` (origin
card, repo, environment, queries, failure criterion, due date, status).

**Never in the checklist:** cleanup of flags or compatibility code (implementation
work that belongs to the original card), running the test suite (validates code,
not the environment), running the deploy, and any query without a verifiable source.

### Knowledge Consolidation System

**Condensed Memory** is the system's long-term memory, organized in **two axes** with disjoint responsibilities:

```
condensed memory/
├── projects/                    # Per-repository memory (stable, transversal)
│   ├── agent_obsidian.md
│   ├── project-example.md
│   └── ecommerce.md
└── features/                    # Per-feature memory (crosses repositories)
    ├── feature-x.md
    ├── feature-y.md
    └── feature-z.md
```

**Two-Axis Model:**
- **Project memory** (`projects/{projeto}.md`) — what is stable and transversal to the repository: architecture, code conventions, tools, setup, stack gotchas. **No feature knowledge.**
- **Feature memory** (`features/{feature}.md`) — business rules, end-to-end flow, contracts between services, decisions and edge cases of that feature, **crossing repositories**.

A card declares its feature in the frontmatter (`feature: feature-x`) and `/condense-memory` **routes** each extracted piece of knowledge to the correct axis, instead of dumping everything into one file. This solves the case where a feature (e.g. feature-x) spans three repositories — the full-flow knowledge lives in a single feature file, accessible from any project.

**Format of the project memory file:**

> Canonical spec: `condensed memory/README.md`. It defines headers, categories,
> formatting rules and the border between the four memories. This block is a
> summary; on divergence, the spec wins.
```markdown
# Condensed Memory - {project_name}

> Última atualização: YYYY-MM-DD
> Cards processados: N
> Origem: [card1, card2, card3]

---

## 🏗️ Arquitetura

### Subsystem Name
Brief description (1-2 lines)
- Technical detail 1
- Technical detail 2
- Example: `code or command`

**Decisão:** Why this architecture was chosen and what problem it solves.

---

## 📋 Padrões e Convenções

### Pattern Name
How to do things consistently
- Rule 1
- Rule 2

**Rationale:** Why we follow this pattern.

---

## 🛠️ Ferramentas e Comandos

### /command-name
What it does (1 line)
- Parameter 1: description
- Parameter 2: description

---

## ⚙️ Configuração

### Environment Variables
- `VAR_NAME`: description and example value

---

## 💡 Aprendizados Chave

- Important insight about trade-off or decision
- Common problem and how to avoid
- Valuable edge case to know
```

**Format of the feature memory file (own categories, not reusing project's):**
```markdown
# Feature - {slug-da-feature}

> Última atualização: YYYY-MM-DD
> Repositórios envolvidos: [repo1, repo2, ...]
> Cards de origem: [card1, card2, ...]

---

## 🔀 Fluxo Ponta a Ponta

### Flow Name
Complete sequence crossing services/repositories
- Step 1 (in {repo}): what happens
- Step 2 (in {repo}): what happens

**Decisão:** Why the flow is this way.

---

## 🤝 Contratos entre Serviços

### Contract Name
What each side sends/consumes
- {service A} sends: fields, format
- {service B} consumes: fields, format

---

## 📐 Regras de Negócio

### Rule Name
Specific rule or validation of the feature
- Expected behavior in each scenario

---

## ⚠️ Edge Cases

- Edge case, intermittency or unexpected behavior
- Known problem and how it was solved
```

**Design Principles:**
- **Two-Axis Routing:** Classify each extracted item as project OR feature before writing, with explicit tie-break (does this knowledge help someone working in another repo of the same feature? → feature)
- **Deduplication:** Consolidate similar information from multiple cards within each axis
- **Highlight Decisions:** Always use `**Decisão:**` or `**Rationale:**` to explain "why"
- **Compact:** Group related items, avoid verbosity
- **Source Once:** List processed cards in header, don't repeat per item
- **Category Navigation:** Use emojis (🏗️📋🛠️⚙️💡 for project; 🔀🤝📐⚠️ for feature) for quick scanning

## Command Workflow

### Complete Lifecycle Example

```bash
# 1. In your project directory
cd ~/workspace/project-example

# 2. Start working on a card
/start-card "implement example task"
# → Creates .agent_obsidian in project root
# → Moves card: 1.not_started → 2.in_progress
# → Creates git branch: feature/implement-example-task
# → Stores current_card in .agent_obsidian

# 3. Work on the card (no argument needed - reads from .agent_obsidian)
/work-on-card
# → Loads card from current_card.path directly
# → Loads the stage's guidance set only (conduct.md §selective loading)
# → Loads condensed memory/projects/project-example.md (project memory)
# → Loads condensed memory/features/{feature}.md (feature memory, if card has feature:)
# → Loads dependent cards
# → Executes tasks
# → Updates card with progress

# 4. Prepare for review
/review-card
# → Validates all tasks completed
# → Creates commit with meaningful message
# → Pushes branch
# → Creates PR with intelligent description
# → Moves card: 2.in_progress → 3.in_review
# → Updates frontmatter with PR info
# → current_card still active in .agent_obsidian

# 5. Complete the card after PR merge
/complete-card
# → Validates documentation complete
# → Verifies post-deploy checks before moving: waits for the deploy in a bounded
#   window (stops without completing if it has not run), runs immediate checks,
#   writes deadline checks to tasks/, records outcomes in "Conhecimento Adquirido"
# → Moves card: 3.in_review → 4.done
# → Updates frontmatter (status: Done, pr_status: Merged)
# → Clears current_card in .agent_obsidian (sets to null)
# → Automatically calls /condense-memory to consolidate knowledge

# 6. Dated post-deploy checks come back later
/check-tasks
# → Lists every pending check in tasks/ whose due date is today or past
# → Runs the ones the user confirms and records the outcome in the file
# → Suggests a correction card when a check fails

# 7. Knowledge automatically available for future tasks
/work-on-card "add scientific mode"
# → Loads condensed memory with learnings from previous card
```

### Optional Arguments Pattern

Most commands accept optional card name. If omitted, they read from `.agent_obsidian`:

```bash
# With argument (searches for card by name)
/work-on-card "my-card-name"

# With the card's absolute path (read directly, no search) — what the dashboard copies
/work-on-card "C:/.../board/2.in_progress/project/my-card-name.md"

# Without argument (uses current_card.path from .agent_obsidian)
/work-on-card
```

**Performance Optimization:** Using the path directly eliminates Glob searches, saving tokens and time.

## Command Reference

### `/board-status`
Shows current state of the Kanban board across all projects.

**Usage:**
```
/board-status
```

**Output:** Card counts in each folder, recent activity.

---

### `/start-card <nome>`
Initiates work on a card.

**Arguments:**
- `<nome>`: Card name (without .md extension), partial path, or the card file's absolute path — a path is read directly, without searching (`guidelines/conduct.md` §Movimentação de cards no board, `is_card_path()` in `commands/lib/common.sh`)

**Actions:**
1. Verifies `$OBSIDIAN_VAULT_PATH` is set
2. Creates/validates `.agent_obsidian` in project root
3. Finds card in `1.not_started/`
4. For implementation cards, detects base branch (`main`/`master`)
5. For implementation cards, **asks the user** whether to switch to the base branch before creating the card branch (skipped when already on the base)
6. For implementation cards, **always runs `git pull`** on the base branch — aborts if it fails
7. Creates git branch `feature/card-name` only for implementation; report, investigation and epic do not use Git branches; experiment does not run Git commands
8. Updates card frontmatter (repo, branch, status, started date)
9. Moves card: `1.not_started/` → `2.in_progress/`
10. Updates `.agent_obsidian` with current_card

**Important:** This is the entry point that initializes state for a project.

---

### `/work-on-card [nome]`
Executes tasks in a card with full context.

**Arguments:**
- `[nome]`: Optional - card name. If omitted, uses `.agent_obsidian`

**Context Loaded (selective, by stage):**
1. Card content (via direct path if from state), read once with the lean read (`IA best practices.md` §6); before editing, only the edited section is re-read
2. Guiding set of the stage (`conduct.md` §"Carregamento de `guidelines/` — seletivo"): `conduct.md` + `IA best practices.md` always, `card work types.md`, `code guidelines.md` before writing code, `commit guidelines.md` before committing — the rules in `conduct.md` take precedence over any other instruction
3. `condensed memory/projects/{project}.md` - project memory (architecture, conventions, tools)
4. `condensed memory/features/{feature}.md` - feature memory (if card has `feature:` frontmatter)
5. Dependent cards referenced as `[[card-name]]`
6. `condensed memory/operational/{area}.md` - execution memory (loaded only by this
   command, and only the areas the task touches): entries with `Confiança: verificado` or `fato` are applied
   (the scale has no `preferência` level — a choice the user asked for is an agreement)
7. Reports `📥 Contexto: {n} arquivos, {KB} KB — {lista}` so sessions can be compared (`scripts/measure-context.py`)

**Actions:**
- Identifies pending tasks (`- [ ]`)
- Executes tasks following the guidelines
- **Operational fallback:** when the standard approach fails and an alternative
  works, records the entry in `condensed memory/operational/{area}.md` (fields per
  `condensed memory/README.md`), respecting the ~40-line ceiling per file
- Marks tasks complete (`- [x]`)
- Documents decisions in "Discussões" section
- Updates "Descrição Técnica" and "Conhecimento Adquirido"
- Commits only for implementation, by logical unit (`guidelines/commit guidelines.md`)

**Path Resolution:**
```
If argument is a card path (ends in .md and has a folder separator or drive letter):
  Read that file directly (no search, no name prompt)

If argument is a name:
  Search recursively in $OBSIDIAN_VAULT_PATH/board/2.in_progress/

If no argument:
  Read .agent_obsidian → Use current_card.path directly (no search!)
```

---

### `/refine-card <nome>`
Analyzes and refines vague or incomplete cards BEFORE starting work.

**Purpose:** Force deep analysis - don't let AI assume how code works, verify actual implementation.

**Context Loaded:**
1. Card
2. The stage's guidance set (`conduct.md` §selective loading); `code guidelines.md` only when the refinement will touch code
3. Condensed memory
4. Dependent cards
5. **Related code in project** - reads actual implementation; exploration spanning many files goes to an exploration subagent that returns conclusions and `file:line` (`IA best practices.md` §1.2)

**Actions:**
1. Analyzes card clarity (description, tasks, dependencies, discussions)
2. Identifies vague points and generates specific questions:
   - Implementation questions
   - Behavior questions
   - Integration questions
   - Code analysis findings
3. Adds questions to "Discussões" section with timestamp
4. **Validates/fills `feature:` in frontmatter** - ensures the card declares its feature (slug) so `/condense-memory` can route knowledge to the correct axis; for `implementation` it also suggests the optional `modelo:` (`haiku | sonnet | opus`) with a one-line justification, filled only after the user answers
5. **Converses with user** to resolve each question
6. Updates card during conversation:
   - Replaces generic tasks with specific actions
   - Updates description if needed
   - Marks questions as resolved
   - Adds identified dependencies
7. For an `epic`, builds the `## Ondas` plan: shows how many cards will be created, how many waves and how many PRs, detects files disputed by cards of the same wave, and asks the user to confirm the PR grouping before writing it (review is the expensive step, so grouping is the user's decision)

**Example Transformation:**
```
BEFORE:
- [ ] Tarefa 1
- [ ] Tarefa 2

AFTER:
- [ ] Create endpoint POST /api/users with email validation
- [ ] Implement UserService with createUser method
- [ ] Add unit tests for data validation
- [ ] Update API documentation
- [ ] Add migration for users table
```

**Multiple Executions:** If run again on the same card, goes deeper:
- More critical analysis
- Macro perspective (how card integrates with larger systems)
- Questions previous assumptions
- Identifies edge cases
- Validates previous resolutions still make sense

---

### `/review-card [nome]`
Prepares card for code review and creates PR.

**Arguments:**
- `[nome]`: Optional - uses `.agent_obsidian` if omitted

**Actions:**
1. Validates all tasks completed (`- [x]`)
2. Checks documentation sections filled
3. Reviews git status and diff
4. Reads the branch history as someone new to the repository; when it fails the
   criterion in `guidelines/commit guidelines.md`, proposes reorganization and
   waits for explicit authorization
5. Suggests/creates commit if changes pending
6. Pushes branch
7. **Intelligently creates PR:**
   - Detects base branch (main/develop)
   - Gets relevant commits: `git log <base>..HEAD --oneline`
   - Ignores trivial commits (typo, lint, format)
   - Groups related commits
   - Detects PR template (`.github/PULL_REQUEST_TEMPLATE.md`)
   - Fills template completely (replaces all TODOs and placeholders)
   - If no template, uses standard format:
     ```markdown
     ## 🧾 Resumo
     [2-3 line summary]

     ## 🔧 O que foi feito
     - [Intelligent grouping of commits]

     ## 🧪 Como testar
     [Suggested steps]

     ## ⚠️ Observações
     [Risks, dependencies, notes]
     ```
   - Output in Portuguese (pt-BR)
   - Focuses on technical and business impact
8. Captures PR number and URL
9. Updates card frontmatter (pr_url, reviewed date)
10. Moves card: `2.in_progress/` → `3.in_review/`
11. **Does NOT clear `.agent_obsidian`** - card still active during review

Only applies to implementation. Reports, investigations, experiments and epics
skip `3.in_review` and go directly from `2.in_progress` to `/complete-card`.

---

### `/review-pr <pr>`
Reviews a **received** pull request using the vault guidelines and the project/feature memories, so every finding cites the rule behind it — and keeps a board card synchronized with the PR lifecycle. GitHub remains read-only.

**Arguments:**
- `<pr>`: Required - PR number or URL
- `[caminho-do-clone]`: Optional - local clone path when the repository is not in `~/workspace/{repo}`

**Actions:**
1. Reads the PR with `gh pr view` (state, `isDraft`, `mergedAt`, author, head SHA, base branch, files, body)
2. Loads the stage's guidance set (`conduct.md` §selective loading): `conduct.md`, `IA best practices.md`, `card work types.md` and `code guidelines.md` — they apply to any repository
3. Locates the PR's card by `pr_url` (frontmatter or legacy PR section) or creates one — every PR has an `implementation` card, with `pr_author` and `feature:` filled
4. Classifies the repository case: cloned with memory, cloned without memory, or not cloned
5. Enumerates changed files with `gh pr diff --name-only`, then reads each file's patch, skipping lockfiles, generated code and binaries
6. Reports findings with `file:line`, severity, cited rule, evidence and a falsification step
7. Keeps findings without a citable rule in a separate **suggestions** section (concrete alternative plus how to test, max 5)
8. Syncs the card with the PR state: `OPEN` → `3.in_review`; draft → not moved; `CLOSED` without merge → `5.archived`; `MERGED` → routes to `/complete-card`
9. On merge, routes knowledge to `/complete-card` → `/condense-memory` (project + feature memory; feature skipped when empty)
10. Documents the review in the card's `### Discussões` without publishing anything
11. Never publishes: no `gh pr review`, `gh pr comment` or review/comment API calls

**Verification cases:** findings citing the violated guideline, PR without card and without clone creating a backlog card, open/closed/merged state sync, and card without `feature:`.

Only applies to implementation. Reports, investigations, experiments and epics
skip `3.in_review` and go directly from `2.in_progress` to `/complete-card`.

---

### `/complete-card [nome]`
Finalizes a card; implementation cards follow merge, while reports, investigations, experiments and epics can finish directly.

**Arguments:**
- `[nome]`: Optional - uses `.agent_obsidian` if omitted

**Actions:**
1. Finds implementation cards in `3.in_review/`; reports, investigations, experiments and epics can be completed from `2.in_progress/`
2. Validates:
   - All tasks in `### Tarefas` completed (the `### Verificação Pós-Deploy` section is not part of this validation)
   - "Descrição Técnica" filled
   - "Conhecimento Adquirido" filled
   - PR merged (if applicable)
   - For `epic`: every card listed in its waves is already in `4.done`; otherwise it stops without completing
   - Shared PR and branch are accepted for the cards of one PR group, whose single PR covers all of them
3. For implementation, **verifies post-deploy checks before moving** (see "Post-Deploy Verification"):
   - Applies the two combined tests (project has deploy **and** change observable); if either fails, skips with the reason in the summary
   - Waits for the deploy inside a bounded window — if it closes without a deploy, **stops without completing** and asks the user to call it again
   - Runs immediate checks; writes deadline checks to `tasks/`
   - Records each outcome in the section and in "Conhecimento Adquirido pela IA"
   - On failure, suggests a correction card and continues completion regardless of the answer
   - Offers the VS Code local automation that calls `/check-tasks`; never creates it silently
4. Updates frontmatter:
   ```yaml
   status: Done
   completed: YYYY-MM-DD
   pr_status: Merged
   ```
5. Moves implementation `3.in_review/` cards and non-code `2.in_progress/` cards to `4.done/`
6. **Clears `.agent_obsidian`:** Sets `current_card: null`
7. For implementation, **returns to the default branch and deletes the card branch:**
   - Detects the default branch (`main`/`master`), preferring `main`
   - Guards against uncommitted changes before the checkout (stops and warns)
   - Runs `git checkout {default}` then `git pull` (aborts on failure)
   - Deletes the card branch with `git branch -d` — never `-D`; if git refuses because of unmerged commits, stops and reports
   - Does **not** delete the remote branch — only prints the cleanup command, since deleting a remote branch is destructive and requires an explicit request
8. Automatically consolidates implementation memory; never consolidates reports, experiments or epics; asks before consolidating investigation findings

---

### `/load-context [nome]`
Loads complete context for a card, or for the project when there is no card (read-only).

**Arguments:**
- `[nome]`: Optional - uses `.agent_obsidian` if omitted; when the state has `current_card: null` the command runs in **project mode** instead of asking for a card name

**Project mode (no card):**
1. Reads `$OBSIDIAN_VAULT_PATH`; an existing `.agent_obsidian` is read-only (no `scripts/init_agent_state.py`, no `validate_agent_state()` repair)
2. Loads the stage's guidance set (`conduct.md` §"Carregamento de `guidelines/` — seletivo") and the project memory (`condensed_memory_path`, or derived from the normalized directory name via `scripts/detect_project.py`)
3. Reads git state only: `git branch --show-current`, `git status --short`, `git log -1 --oneline`, plus ahead/behind from `git status -sb`
4. Lists this repository's cards in `2.in_progress/` and `3.in_review/`, matched by normalizing both the card's `repo:` and the remote to `owner/repo` (handles `https://…` and `git@…`), grouped by folder so the state stays visible
5. **Writes nothing:** no `git checkout`/`git pull`/`git fetch`, no `current_card`, nothing written to `.agent_obsidian`
6. Excludes feature memory (needs the card's `feature:`), operational memory (reserved to `/work-on-card` by `conduct.md`), cards outside the two active folders and branch diffs

**Who reads is not who reasons:** every read below (card, guidelines, memories,
related cards, git state, branch diff — in both modes) runs in `/load-context-read`,
a command with `context: fork`, `model: haiku`, `agent: Explore` and
`background: false`. It returns a fixed summary of up to ~40 lines with
`work_type`, `branch:` and `path` copied literally, and only that summary enters
the main session — which keeps the branch sync because it asks the user and
writes. Where `context: fork` does not exist (Gemini, VS Code skills), the reader
runs inline and returns the same summary.

**Work type deviations (card mode):** branch sync and branch diff analysis run only for `implementation`; `report`, `investigation`, `experiment` and `epic` skip both, while the git state read still happens. Unknown `work_type` values stop the flow before any side effect.

**Actions (card mode):**
1. Reads card (via direct path if from state), once, with the lean read
2. Loads the stage's guidance set (`conduct.md` §selective loading) — never the whole folder
3. Loads condensed memory (both axes: project + feature)
4. Loads dependent cards
5. Checks git status, branch, last commit
6. **Analyzes branch modifications:**
   - Lists commits of the card's branch: `git log origin/<base>..{branch-do-card} --oneline` (still valid after the checkout)
   - Lists modified files (committed and uncommitted)
   - Filters to show only files related to card:
     - Mentioned in card (description, tasks)
     - Match card keywords in path
     - Relevant extensions/directories
   - Excludes: `.obsidian/`, other cards, unrelated configs
   - Shows diff stats for related files
7. **Syncs branch and state:**
   - Compares current branch with the card's `branch:` frontmatter
   - If they diverge, **asks the user** before switching (numbered prompt)
   - Guards against uncommitted changes (stops and warns)
   - Runs `git checkout {branch-do-card}` then **always `git pull`** (aborts on failure)
   - Updates `.agent_obsidian` (`current_card` name/path, corrects moved cards)
8. Presents comprehensive summary:
   - Card state and location
   - Branch sync status and pull result
   - Pending tasks
   - Dependencies
   - Recent discussions
   - Git context
   - Branch modifications (commits, staged, unstaged)
   - Guidelines loaded (the stage's set, with sizes)
   - Condensed memory categories (project + feature)

**Use Cases:**
- Start new work session
- Start a session in a repository that has no active card (project mode)
- Resume after interruption
- Review before PR
- Resume a card that lives on another branch

---

### `/orchestrate-cards [épico|filtro]`
Executes **one wave at a time**, with one subagent per **PR group**, each in its own
`git worktree`, opening the PR as a **draft**.

Processes only implementation cards (including legacy cards without
`work_type`); reports, investigations, experiments and epics are skipped and listed
in the result.

**Arguments:**
- `[épico|filtro]`: name of a card with `work_type: epic` runs **epic mode** (the
  epic's waves); any other value runs **batch mode** filtered by that name; omitted
  runs batch mode over all `1.not_started/`.

**Two modes:**
- **Epic mode:** the epic's `## Ondas` section is the single source of order and
  grouping. Each `### Onda {N}` is a wave; inside it each `**PR {nome}**` opens a
  group whose cards become one PR on one worktree, in sequence; a card without an
  enclosing `**PR …**` block is a group of one. Waves, the epic's `dependents` and
  the file collisions between groups of the same wave are validated — any divergence
  aborts without executing, and the agent never regroups on its own. The epic itself
  is not executed; it is completed last, when every card of its waves is in
  `4.done`.
- **Batch mode:** one wave with every implementation card in `1.not_started/`, one
  group per card.

**Actions:**
1. Validates config and warns if a card is already active in `.agent_obsidian`
2. Builds the plan (waves and PR groups) and **asks for confirmation**; that answer
   is the commit/push/draft-PR authorization
3. Creates a worktree and branch per group and runs **one subagent per group in
   parallel** (groups of different repositories may run in parallel), each executing
   `/start-card` → `/work-on-card` → `/review-card` for its cards in order; the
   subagent runs on the cards' `modelo:` (the largest one in a PR group; empty =
   session model) — the field never changes an interactive `/work-on-card` session
4. Stops the remaining groups on the first block or failure; other waves are never
   started in the same run
5. Consolidates results (completed / blocked / failed) into a report
6. Does **not** merge or consolidate memory — that is `/complete-card`'s job after human review

**Use Cases:**
- Execute an epic's waves, one wave per run
- Batch-process a backlog of ready cards
- Parallelize independent work across cards

---

### `/condense-memory [nome-do-card]`
Consolidates knowledge from completed cards into condensed memory.

Reports and experiments are never consolidated. Investigations are excluded from
batch runs and are processed only when named explicitly.

**Arguments:**
- `[nome-do-card]`: Optional - specific card in `4.done/`. If omitted, processes all unprocessed cards.

**Recommended:** Process cards individually right after completion.

**Actions:**
1. Gets vault path (from `.agent_obsidian` or `$OBSIDIAN_VAULT_PATH`)
2. Detects project: `basename $(pwd)` normalized (lowercase, underscores)
3. Reads the card's `feature:` from frontmatter to determine the target axis
4. For specified card or all unprocessed cards:
   - Extracts from sections:
     - "Descrição"
     - "Conhecimento Adquirido pela IA"
     - "Discussões"
     - "Descrição Técnica" (implementation) or "Descobertas e Conclusões" (investigation)
5. **Applies deduplication:**
   - Identifies repeated information
   - Consolidates related concepts
   - Prioritizes architectural decisions and "why" over implementation details
   - Generates compact summaries
6. **Routes each item to the correct axis** (two-axis model):
   - **Project memory** (`condensed memory/projects/{projeto}.md`) — stable, transversal to the repo:
     - 🏗️ **Arquitetura:** Structural decisions, patterns, integrations
     - 📋 **Padrões e Convenções:** Rules, code conventions, templates
     - 🛠️ **Ferramentas e Comandos:** Slash commands, scripts, libraries
     - ⚙️ **Configuração:** Environment variables, setup, dependencies
     - 💡 **Aprendizados Chave:** Problems/solutions, trade-offs, insights
   - **Feature memory** (`condensed memory/features/{feature}.md`) — crosses repositories:
     - 🔀 **Fluxo Ponta a Ponta:** Complete sequence crossing services/repos
     - 🤝 **Contratos entre Serviços:** What each side sends/consumes
     - 📐 **Regras de Negócio:** Specific rules and validations of the feature
     - ⚠️ **Edge Cases:** Intermittencies, known problems and solutions
   - **Tie-break:** does this knowledge help someone working in another repo of the same feature? → feature
7. Updates the target memory file(s) with the structured, emoji-categorized format
8. Marks processed cards:
   ```markdown
   ---
   > ✅ Conhecimento consolidado em condensed memory (projects/{projeto}.md e/ou features/{feature}.md) em YYYY-MM-DD
   ```

**Key Principles:**
- **Two-Axis Routing:** Classify each item as project OR feature before writing
- **Deduplicate:** If 3 cards mention git, consolidate into one section
- **Highlight Decisions:** Always use `**Decisão:**` or `**Rationale:**`
- **Be Compact:** Group related info, avoid verbosity
- **Source Once:** List processed cards in header, not per item

---

### `/check-tasks`
Executes the dated post-deploy checks queued in `tasks/`.

**Arguments:**
- None. It always works from the `tasks/` queue — no card name, no `current_card`.

**Actions:**
1. Resolves the vault (`$OBSIDIAN_VAULT_PATH`, else `vault_path` from `.agent_obsidian`); never relies on `current_card`, so it behaves the same under a manual call, a VS Code local automation or an external cron
2. Lists `tasks/*.md` and selects every **pending** check whose due date is **today or past** — catch-up by definition, so an execution lost while the machine was off is recovered on the next run
3. Shows the queue and asks which checks to run; confirmation comes from the user or from the authorization recorded when the automation was created, and without either it only lists
4. Runs the confirmed checks — read-only queries only, only the ones declared in the file, following the pointer in `memoria_consultas`
5. Records the outcome in the file itself (`status: verificado | falhou | inconclusivo`, `verificado_em`, `### Resultado`) and keeps the file in `tasks/` as history
6. On failure, suggests a correction card (`/create-card` only after confirmation)
7. Never writes to `board/` or to condensed memory

---

### `/init`
Analyzes codebase and creates CLAUDE.md file (standard onboarding command).

**Actions:**
- Explores repository structure
- Identifies key patterns and architecture
- Creates comprehensive CLAUDE.md documentation
- Focuses on "big picture" requiring multi-file understanding

---

## Environment Setup

### Required Environment Variable

Add to your shell config (`~/.zshrc` or `~/.bashrc`):

```bash
export OBSIDIAN_VAULT_PATH="/Users/user/workspace/obsidian/user"
```

Verify:
```bash
echo $OBSIDIAN_VAULT_PATH
```

### Command Installation

Commands are defined in `commands/*.md` and synced to `~/.claude/commands/` via:

```bash
./sync-commands.sh
```

On Windows, use `.\sync-commands.ps1` instead.

This script:
- Copies all `commands/*.md` to `~/.claude/commands/`
- Makes them available as slash commands globally in Claude Code
- Generates VS Code skills in `~/.agent_obsidian/skills/` (structure below)

Verify installation:
```bash
ls ~/.claude/commands/
```

Should show: `board-status.md`, `start-card.md`, `work-on-card.md`, `review-card.md`, `review-pr.md`, `complete-card.md`, `load-context.md`, `load-context-read.md`, `refine-card.md`, `orchestrate-cards.md`, `condense-memory.md`

**Command frontmatter.** A command may start with a YAML frontmatter (`description`,
`model`, `context`, `agent`, `background`, `allowed-tools`, `argument-hint`). Claude
Code receives the file as is; the VS Code skill gets a single `---` block with
`name`/`description` merged in; the Gemini TOML takes its description from the first
line after the frontmatter. Both drop `model`, `context`, `agent` and `background`,
which only Claude Code understands. `model:` is used **only with `context: fork`**
(`guidelines/IA best practices.md` §1.5) — today on `/board-status` and
`/load-context-read`.

**Retired commands.** `get-vault-path`, `detect-project`, `resolve-card` and
`init-agent-state` are deterministic and became scripts (`scripts/get_vault_path.py`,
`scripts/detect_project.py`, `scripts/resolve_card.py`, `scripts/init_agent_state.py`).
The sync deletes their installed copies in `~/.claude/commands`, `~/.gemini/commands`
and `~/.agent_obsidian/skills`.

**Validating the sync without touching installed commands:** set
`AGENT_OBSIDIAN_SYNC_HOME` to a temporary folder — the destinations move under it.

### VS Code Skills Installation

Skills are installed in `~/.agent_obsidian/skills/` with the correct VS Code structure:

```
~/.agent_obsidian/skills/
├── board-status/
│   └── SKILL.md
├── start-card/
│   └── SKILL.md
├── work-on-card/
│   └── SKILL.md
└── ...
```

**Important:** Each skill must be in its own folder with a `SKILL.md` file. The `SKILL.md` must start with YAML frontmatter where `name` is **exactly equal to the folder name** (lowercase with hyphens/numbers):

```yaml
---
name: start-card
description: Skill do Agent Obsidian para gerenciar o board Kanban em Obsidian.
---
```

If the `name` doesn't match the folder name, VS Code may silently ignore the skill.

The `sync-commands.sh` (Linux/macOS) and `sync-commands.ps1` (Windows) scripts
automatically generate these skills from `commands/*.md`.

### Git & GitHub CLI

Required tools:
- Git (version control)
- `gh` (GitHub CLI) - for automatic PR creation in `/review-card`

Install gh:
```bash
brew install gh
gh auth login
```

## Guidelines

All work done by `/work-on-card` follows the files in `guidelines/`:

- **`conduct.md`** — agent behavior rules; the sections in the file are the
  authoritative list. **Has precedence over any other instruction.**
  The full order is `conduct.md` > explicit request of the task > recorded
  agreement (`condensed memory/agreements/`) > the other versioned guidelines —
  by the user's choice, a local agreement beats a shared guideline on this
  machine, and nothing overrides `conduct.md`.
- **`code guidelines.md`** — development standards
- **`commit guidelines.md`** — commit history composition: unit of commit,
  message form, when the narrative is built and how it is verified
- **`IA best practices.md`** — AI context, tooling and card-reading practices
- **`card work types.md`** — work-type behavior and lifecycle

Commands load **the set of the stage**, not the folder: `conduct.md` and
`IA best practices.md` always; `card work types.md` in card commands;
`code guidelines.md` when code is written or reviewed; `commit guidelines.md`
when history is written or verified. The matrix lives in `conduct.md`
§"Carregamento de `guidelines/` — seletivo", inside a `context-matrix` block that
`scripts/measure-context.py` reads — a new directive is registered there.

Context cost is measured, not estimated:

```bash
python scripts/measure-context.py budget --card "{card}" --lean --operational git,shell --agreements commit-language
python scripts/measure-context.py card --path "{card}"
python scripts/measure-context.py session --chat chat.json
```

`budget` compares the selective set with the old whole-folder rule, `card` shows
what the lean read keeps per section, and `session` counts requests, tool calls,
prompt tokens per request and repeated reads.

**Core Principles:**
- SOLID principles
- DRY (Don't Repeat Yourself)
- KISS (Keep It Simple, Stupid)
- Clear, descriptive naming
- Small, focused functions
- Proper error handling
- Tests when necessary
- Lint before finishing

Commands automatically load and apply these guidelines when writing code.

## Integration with Git

### Branch Management

- For implementation, `/start-card` asks whether to switch to the base branch (`main`/`master`), then **always pulls** before creating the branch
- `/start-card` creates `feature/card-name` only for implementation; reports and investigations do not use branches, and experiments do not run Git commands
- Branch name stored in card frontmatter
- `/review-card` validates branch, creates commit and pushes only for implementation
- `/complete-card` returns to the default branch and deletes the local card branch only for implementation

### Commit Strategy

The rule lives in `guidelines/commit guidelines.md`: the history tells how the
solution evolved, with one responsibility per commit and a message that
communicates intent. Commits apply only to implementation cards.

- `/work-on-card` composes commits as each logical unit closes — the card task is the unit of work, not the unit of commit
- Commit messages use the `{type}: {imperative subject}` form, with types such as `feat`, `fix`, `refactor`, `docs`, `test` and `chore`
- `/review-card` reads the branch history against the guideline; if it fails, it proposes reorganization, which requires explicit authorization (`guidelines/conduct.md`)

### PR Creation Intelligence

`/review-card` generates PR descriptions by:
1. Analyzing commit history since base branch
2. Reading card description and tasks
3. Detecting and filling PR templates
4. Grouping related changes
5. Highlighting business and technical impact
6. Suggesting test steps based on changes

## Best Practices

### Starting a New Task

1. Create card in Obsidian vault `board/1.not_started/`
2. If vague, run `/refine-card` to clarify before starting
3. Run `/start-card` in your project directory
4. Use `/work-on-card` to execute tasks (it documents decisions in "Discussões")

### During Development

- Keep card updated with decisions in "Discussões"
- Mark tasks as complete as you finish them
- Document technical details in "Descrição Técnica"
- Document learnings in "Conhecimento Adquirido"
- Use `/load-context` if you lose track or switch contexts

### Before Review

- Ensure all tasks marked `- [x]`
- Fill "Descrição Técnica" and "Conhecimento Adquirido"
- Run `/review-card` to create PR

### After PR Merged

- Run `/complete-card`
- Knowledge automatically consolidated for future use

### Multiple Projects

Each project has its own:
- `.agent_obsidian` (independent state)
- Project memory file (`condensed memory/projects/{projeto}.md`)
- Active card (one per project)

Feature memory (`condensed memory/features/{feature}.md`) is **shared across projects** — a feature spanning multiple repos consolidates its knowledge in one file, accessible from any project.

Switch between projects by just `cd`-ing - commands adapt automatically.

## Advanced Topics

### Handling Dependencies Between Cards

Declare the two directions in the card's frontmatter: `depends_on` for what this
card needs, `dependents` for who needs this card.

```yaml
depends_on:
  - "[[authentication-card]]"
  - "[[database-migration-card]]"
dependents:
  - "[[checkout-card]]"
```

Both are plain Obsidian wiki-links, so the properties panel renders them as
clickable links and the backlink panel still works. `dependents` exists to make
the reverse direction explicit: whoever works on this card sees who will be
affected before changing a contract or decision.

Cards created before this convention used the `### Dependências` and
`### Dependentes` sections instead. Every reader — the commands and the
dashboard plugin — checks the property first and falls back to the section, so
both forms keep working.

`/work-on-card`, `/load-context` and `/refine-card` automatically load both the cards this card depends on and the cards that depend on it. `/orchestrate-cards` uses the same information to order parallel execution, with the epic's waves taking precedence over the children's `depends_on`; a child's link to its epic is kinship, not an execution dependency.

There is no version or timestamp tracking between cards — the correlation is the link itself.

### Knowledge Retention

The system builds knowledge over time:
1. **Per Card:** "Conhecimento Adquirido" section
2. **Per Project:** `condensed memory/projects/{projeto}.md` (project memory)
3. **Per Feature:** `condensed memory/features/{feature}.md` (feature memory, crosses repos)
4. **Per Machine:** `condensed memory/agreements/{tema}.md` (working agreements the user declared)
5. **Guidelines:** Shared standards across all projects (`guidelines/`)

This creates a feedback loop:
- New task → Load condensed memory (both axes)
- Complete task → Document learnings
- Finalize card → Consolidate into condensed memory (routed to project and/or feature)
- Future tasks → Benefit from past learnings

### Refinement Workflow for Vague Cards

New cards often lack detail. Use `/refine-card` to:
1. Load the stage's context (card, guidance set, condensed memory)
2. Analyze actual code (not assumptions)
3. Generate specific technical questions
4. Converse with user to resolve ambiguity
5. Transform generic tasks into specific actions
6. Update card in real-time during conversation

Run multiple times for deeper analysis (macro view, edge cases, challenge assumptions).

### State Recovery

If `.agent_obsidian` is lost or corrupted:
- Any command will recreate it with defaults
- You'll need to manually specify card names until you start/resume a card
- No data loss - cards are in centralized vault

If you're unsure which card you were working on:
```
/board-status
# Look in 2.in_progress/ for your project's cards
```

## Troubleshooting

### Commands not found
- Check `~/.claude/commands/` exists and contains .md files
- Run `./sync-commands.sh` (Linux/macOS) or `.\sync-commands.ps1` (Windows) from vault directory

### $OBSIDIAN_VAULT_PATH not set
- Add to shell config and `source` it
- Or set temporarily: `export OBSIDIAN_VAULT_PATH="/path/to/vault"`

### Card not found
- Use `/board-status` to see available cards
- Check spelling (case-sensitive)
- Ensure card is in expected folder for the command

### .agent_obsidian issues
- Commands will auto-recreate if missing
- Never commit it — it holds machine-local state (see `guidelines/conduct.md`)
- If corrupted, delete and let it regenerate

### PR creation fails
- Ensure `gh` is installed: `brew install gh`
- Authenticate: `gh auth login`
- Check remote exists: `git remote -v`

## File Structure Reference

```
/Users/user/workspace/obsidian/user/
├── board/
│   ├── 0.backlog/            # Raw ideas (not refined/prioritized)
│   ├── 1.not_started/        # Refined cards waiting to start
│   ├── 2.in_progress/        # Active cards
│   ├── 3.in_review/          # Cards in PR review
│   ├── 4.done/               # Completed cards (source for memory)
│   └── 5.archived/           # Old/cancelled cards
├── commands/                 # Slash command definitions (sync to ~/.claude/commands/)
│   ├── board-status.md
│   ├── start-card.md
│   ├── work-on-card.md
│   ├── refine-card.md
│   ├── review-card.md
│   ├── review-pr.md
│   ├── complete-card.md
│   ├── check-tasks.md
│   ├── load-context.md
│   ├── load-context-read.md  # Reading half of /load-context (context: fork, model: haiku)
│   ├── orchestrate-cards.md
│   └── condense-memory.md
├── tasks/                    # Dated post-deploy checks (queue, outside the board)
│   ├── .gitkeep
│   └── {card}-{YYYY-MM-DD}.md # Local, not versioned
├── condensed memory/         # Knowledge bases in four axes
│   ├── README.md             # Format spec for the four axes (versioned)
│   ├── projects/             # Per-repository memory (stable, transversal)
│   │   ├── .gitkeep
│   │   ├── agent_obsidian.md
│   │   ├── {project1}.md
│   │   └── {project2}.md
│   ├── features/             # Per-feature memory (crosses repositories)
│   │   ├── .gitkeep
│   │   ├── feature-x.md
│   │   └── feature-y.md
│   ├── operational/          # Execution memory — loaded only by /work-on-card
│   │   ├── .gitkeep
│   │   └── {area}.md         # Local, not versioned — git, github, shell, vscode
│   └── agreements/           # Working agreements — read by every command
│       ├── .gitkeep
│       └── {tema}.md         # Local, not versioned — Carga: sempre | sob demanda
├── templates/
│   ├── card/
│   │   ├── implementation.md
│   │   ├── report.md
│   │   ├── investigation.md
│   │   ├── experiment.md
│   │   └── epic.md         # Waves and PR groups of an epic card
│   └── tasks/
│       └── verificacao-pos-deploy.md   # Format of a queued post-deploy check
├── guidelines/               # Agent directives (loaded per stage, see conduct.md)
│   ├── conduct.md            # Agent behavior rules (precedence)
│   ├── code guidelines.md    # Development standards
│   ├── commit guidelines.md  # Commit history composition
│   ├── IA best practices.md  # AI context and tooling practices
│   └── card work types.md    # Work-type behavior and lifecycle
├── scripts/
│   ├── measure-context.py    # Context cost: loading profiles, card sections, session metrics
│   ├── get_vault_path.py     # Vault path: .agent_obsidian > $OBSIDIAN_VAULT_PATH
│   ├── detect_project.py     # Normalized project name (memory file name)
│   ├── resolve_card.py       # Card name or path → absolute path (recursive search)
│   ├── init_agent_state.py   # Creates/repairs .agent_obsidian (source of validate_agent_state)
│   └── test_*.py             # Tests: python scripts/test_card_scripts.py
├── docs/                     # Project documentation (PDFs, specs)
├── sync-commands.sh          # Sync commands to ~/.claude/commands/ (Linux/macOS)
├── sync-commands.ps1         # Sync commands to ~/.claude/commands/ (Windows)
├── SETUP.md                  # Setup instructions
└── CLAUDE.md                 # This file
```

## Summary

**Agent Obsidian** is a task management system that:
- Uses Obsidian as a Kanban board (folders = states)
- Integrates with Claude Code via custom slash commands
- Tracks state per project via `.agent_obsidian` files
- Verifies post-deploy behavior inside `/complete-card`, with deadline checks queued in `tasks/` for `/check-tasks`
- Consolidates knowledge via condensed memory (four axes: project, feature, operational, agreements)
- Automates git workflow (branches, commits, PRs)
- Builds long-term memory through completed cards
- Enables AI to work on tasks with full context and standards

The system is designed for **zero configuration** (auto-creates state), **multi-project support** (independent states), and **knowledge retention** (past learnings inform future work).
