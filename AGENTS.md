# Agent Obsidian

Kanban board in an Obsidian vault driven by commands published as Agent Skills
(any compatible tool: Claude Code, Copilot, Gemini CLI, Codex…), with
knowledge consolidated into "condensed memory". This repository **is** the vault's
versioned part: commands, guidelines, templates, scripts and the memory spec.

This file is a map, not a reference. Each rule lives in one source of truth —
read that file instead of restating it here. On divergence, the source wins.

## Where each rule lives

| Topic | Source of truth |
|---|---|
| Agent behavior, precedence, which guideline each stage loads (`context-matrix`) | `guidelines/conduct.md` |
| Work types (`implementation`, `report`, `investigation`, `experiment`, `epic`) and their allowlists | `guidelines/card work types.md` |
| Code standards | `guidelines/code guidelines.md` |
| Commit unit and message form (`{type}: {imperative subject}`) | `guidelines/commit guidelines.md` |
| Context/tooling practices, lean card read, command `model:` only with `context: fork`, card `complexity:` → model per tool | `guidelines/IA best practices.md` |
| Memory format, the four axes, routing and border between them, project index (card `repo:` → clone → memory) | `condensed memory/README.md` |
| Card of another project (Git with `-C`, state only in the session's `.agent_obsidian`) | `guidelines/conduct.md` §Card de outro projeto |
| Parallel sessions (no-argument commands in the vault ask for the card; same repo, one card at a time) | `guidelines/conduct.md` §Sessões paralelas |
| Card shapes, epic `## Ondas` (waves / PR groups), post-deploy task file | `templates/card/*.md`, `templates/tasks/verificacao-pos-deploy.md` |
| What a command does | `commands/{command}.md` (shared shell helpers in `commands/lib/common.sh`) |
| User-facing overview and setup | `README.md`, `SETUP.md` |

## Core model (short)

- **Board:** folders are states — `board/0.backlog → 1.not_started → 2.in_progress → 3.in_review → 4.done`, plus `5.archived`. Only `implementation` uses `3.in_review`; other types complete straight from `2.in_progress`.
- **State file:** `.agent_obsidian` (JSON, version 2.0) at each *project* root holds `vault_path`, `guidelines_path` (the folder), `condensed_memory_path` and `current_card`. Created/repaired by `scripts/init_agent_state.py`; never committed (conduct rule, not `.gitignore`).
- **Memory axes:** `projects/{repo}.md`, `features/{feature}.md` (derived from the card's `feature:`), `operational/{area}.md` (only `/work-on-card`), `agreements/{tema}.md` (every command). Precedence: `conduct.md` > explicit request > agreement > other guidelines.
- **Dependencies:** frontmatter `depends_on` / `dependents` as `[[wiki-links]]`; legacy `### Dependências` sections are still read as fallback.
- **Post-deploy checks:** `### Verificação Pós-Deploy` sits outside `### Tarefas`; run inside `/complete-card`, deadline checks queued in `tasks/` for `/check-tasks`. Details in `commands/complete-card.md`.
- **Card argument:** commands accept a name, or an absolute `.md` path read directly (`is_card_path()` in `commands/lib/common.sh`); with no argument they use `current_card.path`.

## What is versioned

`.gitignore` is a whitelist (`*` then `!…`). Versioned: `README.md`, `AGENTS.md`,
`CLAUDE.md` (only `@AGENTS.md`, the import Claude Code reads), `SETUP.md`,
`sync-commands.*`, `guidelines/`, `commands/`, `scripts/`, `templates/`,
`condensed memory/README.md` and the `.gitkeep` of each board folder, memory folder and `tasks/`.
Cards, memory content, `tasks/*.md` and `docs/` are local. A new versioned path
needs a `!` entry.

**Versioned files are public: never name personal or private projects in them**
(repos, apps, PRs, local paths), including in examples, code comments and tests.
The same goes for branch names, commit messages and PR titles and descriptions.
Use generic names such as `my_app` and `github.com/user/my-app`. Real names belong
only in local content: cards and memory. `scripts/check_public_names.py` enforces it:
`--install-hooks` blocks such commits, `--stdin` checks PR text before publishing.

## Before answering about a project

When the user mentions a project, app or feature, search `condensed memory/`
for that name and read the matching files before answering. The name may differ
from the repo's. Never say you don't know a name without searching first.
Read only what matches, not the whole folder.

## Every change request becomes a card

When the user asks for a change (code, docs, config, in this or another project)
outside a card, create the card with `/create-card` before editing anything. If a
card already covers the request, use it instead of creating another. For something
simple (a typo, a one-line tweak), ask whether the user wants a card or the change
made directly. Questions and read-only lookups need no card.

## Always keep the card up to date

Skills already write to the card; free conversation between them does not. Whenever
the user asks, decides or finds out something, or you do something, update the card in
the same reply, without being asked. Update every section the change touches, not just
a note at the end: description, tasks, discussions, what was done (also outside the
repository) and what was learned. Fix text that is no longer true.
Details in `guidelines/conduct.md` §Card sempre atualizado.

## Every card stage runs its skill

Mandatory, even when the request does not name the skill:

| The user asks to | Skill |
|---|---|
| Create a card | `create-card` |
| Refine it | `refine-card` |
| Start it | `start-card` |
| Work on it, continue, "begin with X" | `work-on-card` |
| Open the PR, send to review | `review-card` |
| Review a PR | `review-pr` |
| Finish it after the merge | `complete-card` |

Several stages in one request run one skill each, in order. Load the skill again for
every card, even in a long session or after the history was summarized; never redo its
steps by hand. If it cannot be loaded, say so and follow `commands/{name}.md`. At the
end of each stage, say which skill was used.

This section and the previous three only load in sessions opened in the vault;
`scripts/global_instructions.py` carries a short version to every other folder.
Change them together, along with `guidelines/conduct.md` §Skills do fluxo and
§Card sempre atualizado.

## Working on this repository

**Any AI tool must be able to use this project.** Do not make a command,
guideline or script depend on one vendor: describe the capability, not the
product, and give a fallback when a tool lacks it (`guidelines/IA best practices.md`
§1.6). Tool-specific details belong only in the per-tool tables and sync targets.
Automation goes in scripts or Git, not in one tool's hooks or private memory.

**Commands → Agent Skills.** Edit `commands/*.md`, then run
`./sync-commands.sh` (or `.\sync-commands.ps1` on Windows), thin wrappers of
`scripts/sync_skills.py`. The sync:
- writes `{name}/SKILL.md` to `~/.claude/skills` (all frontmatter fields), `~/.copilot/skills` and `~/.agents/skills` (Gemini CLI and Codex), each keeping only the fields it accepts — the per-target field table lives in `TARGETS`;
- derives `name` from the file name; every command needs its own `description` (≤ 1024 chars). Validation fails before writing anything;
- removes retired commands (`RETIRED_COMMANDS`) and the generated `lib/` from the skill folders; old-format copies (`~/.claude/commands`, Gemini TOML, `~/.agent_obsidian/skills`) only after confirmation or `--remove-legacy`;
- writes under `$AGENT_OBSIDIAN_SYNC_HOME` instead of `$HOME` when set — use a temp folder to validate without touching installed skills.

Only `commands/` is synced; editing guidelines, templates or docs needs no sync.

**Tests and measurement:**

```bash
python scripts/test_card_scripts.py
python scripts/test_measure_context.py
python scripts/test_sync_skills.py
python scripts/test_install.py
python scripts/test_check_public_names.py
python scripts/test_global_instructions.py
python scripts/measure-context.py budget --card "{card}" --lean
```

A new guideline must be registered in the `context-matrix` block of
`guidelines/conduct.md` (read by `measure-context.py`), not in state.

**When a change adds or alters a command**, update its `commands/*.md`, the
user-facing lists in `README.md` / `SETUP.md`, and this map only if a source of
truth moved. Do not copy command behavior into this file.

**Language:** commands, guidelines, memory and PR descriptions are pt-BR.
