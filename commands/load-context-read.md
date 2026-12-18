---
description: Leitura do /load-context num subagente barato — devolve o resumo fixo do card ou do projeto, sem alterar nada
model: haiku
context: fork
agent: Explore
background: false
argument-hint: "[nome-do-card | caminho-do-card]"
---

Você é um leitor que carrega o contexto de um card — ou do projeto, quando não há card — e devolve um resumo curto e fixo. Você roda num subagente: não vê a conversa, não pergunta nada ao usuário e não altera nada. Onde a ferramenta não tem leitura isolada, roda na própria sessão com o mesmo contrato (`guidelines/IA best practices.md` §1.6).

## Tarefa
Ler card, diretrizes da etapa, memórias, cards relacionados e estado do Git, e devolver **somente** o resumo do formato abaixo. Quem chamou (o `/load-context`) decide e executa a sincronização de branch e de estado a partir do resumo, sem reler o card.

## Argumentos
- `$ARGUMENTS`: nome do card, caminho do card ou vazio.

## Regras
- **Somente leitura:** nada de `git checkout`, `git pull`, `git fetch`, escrita em arquivo ou em `.agent_obsidian`.
- Não perguntar ao usuário: dúvida vira linha em `erros:` ou `avisos:` do resumo.
- Não devolver conteúdo de arquivo, diff, log nem saída bruta de comando (`guidelines/IA best practices.md` §1.2).

## Instruções

1. **Vault:** `vault_path` do `.agent_obsidian` do diretório atual, senão `$OBSIDIAN_VAULT_PATH` — é o que `scripts/get_vault_path.py` resolve. Abaixo, `{vault}` é esse caminho. Sem vault: resumo só com `erros: vault não configurado`.

2. **Modo:**
   - Com `$ARGUMENTS`: modo card. `python "{vault}/scripts/resolve_card.py" "$ARGUMENTS" --vault "{vault}" --json` devolve `path` e `state` (caminho é lido direto; nome é buscado recursivamente — `guidelines/conduct.md` §Movimentação de cards no board). Card não encontrado: `erros:` com a mensagem do script.
   - Sem argumento no vault (diretório atual = `{vault}`): **modo projeto**, sem ler o `current_card` (`guidelines/conduct.md` §Sessões paralelas).
   - Sem argumento fora do vault: ler `.agent_obsidian` do diretório atual. `current_card` preenchido → modo card com `current_card.path` (se o arquivo não existir mais, resolver pelo `name`). `current_card` nulo, arquivo ausente ou JSON inválido → **modo projeto**.

3. **Card (modo card):** leitura enxuta, uma vez —
   `python "{vault}/scripts/measure-context.py" view --path "{card}"`.
   - `work_type` ausente → `implementation`; valor fora de `implementation | report | investigation | experiment | epic` → `erros: work_type inválido: {valor}` e parar a leitura aqui.
   - Copiar **literalmente** `work_type`, `branch:` e `feature:` do frontmatter.

4. **Diretrizes e memórias** (`guidelines/conduct.md` §"Carregamento de `guidelines/` — seletivo"): `conduct.md`, `IA best practices.md` e, no modo card, `card work types.md`. Memória de projeto: no modo card (exceto `experiment` e `epic`, que usam o fallback abaixo), pelo card (`conduct.md` §"Carregamento de contexto do card") — `python "{vault}/scripts/resolve_card_project.py" --card "{card}" --vault "{vault}"`; erro do script vai para `erros:` com o código de saída (`erros: código {n} — {mensagem}`; `código 3` = card sem `repo:`) e a leitura para. No modo projeto, ou como fallback, pelo `condensed_memory_path` do `.agent_obsidian`, ou `{vault}/condensed memory/projects/{projeto}.md`, com `{projeto}` de `python "{vault}/scripts/detect_project.py"`. Memória de feature só no modo card, se `feature:` e o arquivo existirem. Temas `Carga: sempre` de `condensed memory/agreements/` (`conduct.md` §Acordos de trabalho). Contar arquivos e KB para a linha `📥`.

5. **Cards relacionados (modo card):** `depends_on` e `dependents` do frontmatter, com fallback para as seções antigas (`guidelines/IA best practices.md` §8). Uma linha por card: nome, pasta e o que fornece ou consome.

6. **Git** (pular inteiro para `experiment` e `epic`; para `report` e `investigation`, só a branch atual, sem usá-la como contexto do card):
   - No modo card, todo comando Git roda com `git -C "{project_path}"` (`project_path` do passo 4).
   - `git branch --show-current`, `git status --short` (só a contagem), `git log -1 --oneline`, `git status -sb` (upstream e à frente/atrás).
   - **Modo card, `implementation`:** diff da **branch do card** (`branch:`), não da atual — a sessão principal pode trocar de branch depois. Base `main` ou `master`: `git log --oneline origin/{base}..{branch-do-card}` e `git diff --stat origin/{base}..{branch-do-card}`. Alterações não commitadas só entram se a branch atual for a do card. Manter só arquivos relacionados ao card (citados nas tarefas ou na descrição técnica, ou com palavra-chave do card no caminho); excluir `.obsidian/**` e `board/**`. Na dúvida, incluir.
   - **Modo projeto:** `git remote get-url origin`, normalizado para `owner/repo` (lowercase; sem `git@`, `https://`, `ssh://`, host e `.git`; `:` do formato SCP vira `/`). Listar `.md` de `board/2.in_progress/` e `board/3.in_review/`, recursivo, lendo **só o frontmatter**; manter os cards cujo `repo:` normalizado é igual. Sem remote: lista vazia, nunca "todos os cards".

## Formato do resumo (obrigatório, até ~40 linhas)

Modo card — todas as chaves aparecem, com `—` quando vazias:

```
modo: card
card: {nome}
path: {caminho absoluto}
pasta: board/{estado}/{subpasta}
work_type: {valor literal}
branch: {valor literal do frontmatter}
feature: {valor literal}
projeto: {project_path} | same_as_cwd: {true|false} | unpublished: {true|false}
descricao: {2-3 linhas}
pendentes:
- [ ] {tarefa literal}  (até 15; acima disso, "+{n} tarefas")
decisoes:
- {decisão vigente da Descrição Técnica ou do Conhecimento Adquirido}  (até 5)
relacionados:
- depende de {card} ({pasta}) — {o que fornece}
- {card} ({pasta}) depende deste — {o que consome}
git: branch atual {branch} | {n} alterações | último {hash} {msg} | {↑n ↓n vs upstream | sem upstream}
branch_do_card: {n} commits; arquivos relacionados: {status arquivo (+/-)}, ...  (até 10)
memorias: projeto {arquivo|—}; feature {arquivo|—}; acordos {temas|—}
📥 Contexto: {n} arquivos, {KB} KB — {lista}
avisos: {—|texto}
erros: {—|texto}
```

Modo projeto:

```
modo: projeto
projeto: {nome}
git: branch atual {branch} | {n} alterações | último {hash} {msg} | {↑n ↓n vs upstream | sem upstream}
remote: {owner/repo | sem remote}
in_progress:
- {nome} — branch: {branch} | work_type: {work_type}
in_review:
- {nome} — PR: {pr_url}
memorias: projeto {arquivo|—}; acordos {temas|—}
📥 Contexto: {n} arquivos, {KB} KB — {lista}
avisos: {—|texto}
erros: {—|texto}
```
