#!/usr/bin/env bash

# common.sh - Funções bash reutilizáveis para comandos do Agent Obsidian
# Este arquivo contém funções auxiliares que eliminam duplicação entre comandos

set -euo pipefail

# ============================================================================
# validate_agent_state()
# ============================================================================
# Valida e cria o arquivo .agent_obsidian se necessário
#
# Comportamento:
# - Se .agent_obsidian não existe, cria com estrutura padrão (version 2.0)
# - Se existe mas JSON inválido, recria
# - Se existe e é válido mas version < 2.0, migra condensed_memory_path para o
#   novo layout de dois eixos (projects/{projeto}.md) em vez de manter o antigo
# - Se vault_path no JSON difere de $OBSIDIAN_VAULT_PATH, atualiza
# - Se guidelines_path não bate com o path canônico atual (ex: pasta movida),
#   reescreve — auto-reparo
# - Remove chaves obsoletas de guidelines (code_guidelines_path, conduct_path),
#   substituídas por guidelines_path
# - Retorna 0 se sucesso, 1 se erro
#
# Requer: $OBSIDIAN_VAULT_PATH definido
# Output: JSON válido em .agent_obsidian
# ============================================================================
validate_agent_state() {
  local vault_path="${OBSIDIAN_VAULT_PATH:-}"

  if [[ -z "$vault_path" ]]; then
    echo "❌ OBSIDIAN_VAULT_PATH não está definido" >&2
    echo "Configure: export OBSIDIAN_VAULT_PATH=\"/caminho/para/vault\"" >&2
    return 1
  fi

  local agent_file=".agent_obsidian"
  local project_name
  project_name=$(pwd | xargs basename | tr '[:upper:]' '[:lower:]' | tr '-' '_' | tr ' ' '_')

  local guidelines_path="${vault_path}/guidelines"
  local condensed_memory_path="${vault_path}/condensed memory/projects/${project_name}.md"

  # Se arquivo não existe ou não é JSON válido, criar
  if [[ ! -f "$agent_file" ]] || ! jq empty "$agent_file" 2>/dev/null; then
    cat > "$agent_file" <<EOF
{
  "version": "2.0",
  "vault_path": "${vault_path}",
  "guidelines_path": "${guidelines_path}",
  "condensed_memory_path": "${condensed_memory_path}",
  "current_card": null
}
EOF
    echo "✅ .agent_obsidian criado" >&2
  else
    # Arquivo existe e é JSON válido. Verifica versão para migração.
    local current_version
    current_version=$(jq -r '.version // "1.0"' "$agent_file")

    if [[ "$current_version" != "2.0" ]]; then
      # Migra para o novo layout de dois eixos: reescreve condensed_memory_path
      # e bumpar version. Mantém os demais campos (vault_path, current_card).
      jq --arg path "$condensed_memory_path" \
         --arg version "2.0" \
         '.version = $version | .condensed_memory_path = $path' \
         "$agent_file" > "${agent_file}.tmp" && mv "${agent_file}.tmp" "$agent_file"
      echo "✅ .agent_obsidian migrado para version 2.0 (novo layout de memória)" >&2
    fi

    # Auto-reparo do path de guidelines: se o path gravado não bate com o
    # canônico atual (ex: pasta movida), reescreve. Evita exigir edição manual
    # do .agent_obsidian em cada projeto.
    local stored_guidelines
    stored_guidelines=$(jq -r '.guidelines_path // ""' "$agent_file")

    if [[ "$stored_guidelines" != "$guidelines_path" ]]; then
      jq --arg guidelines "$guidelines_path" \
         '.guidelines_path = $guidelines' \
         "$agent_file" > "${agent_file}.tmp" && mv "${agent_file}.tmp" "$agent_file"
      echo "✅ .agent_obsidian atualizado com o path atual de guidelines" >&2
    fi

    # Remove chaves obsoletas: os paths por arquivo (code_guidelines_path,
    # conduct_path) foram substituídos por guidelines_path — os comandos leem a
    # pasta inteira, então apontar arquivo por arquivo não faz sentido.
    if jq -e 'has("code_guidelines_path") or has("conduct_path")' "$agent_file" >/dev/null 2>&1; then
      jq 'del(.code_guidelines_path, .conduct_path)' \
         "$agent_file" > "${agent_file}.tmp" && mv "${agent_file}.tmp" "$agent_file"
      echo "✅ .agent_obsidian limpo: paths por arquivo substituídos por guidelines_path" >&2
    fi
  fi

  return 0
}

# ============================================================================
# get_feature_memory_path()
# ============================================================================
# Deriva o path do arquivo de memória de feature a partir do campo `feature:`
# do frontmatter de um card.
#
# Args:
#   $1: Path do arquivo markdown do card
#   $2: Vault path (opcional; usa $OBSIDIAN_VAULT_PATH se omitido)
#
# Output: Path completo para condensed memory/features/{feature}.md
# Return: 0 se o card tem feature:, 1 se não tem (sem output)
#
# Exemplo:
#   feature_path=$(get_feature_memory_path "card.md" "$vault_path")
# ============================================================================
get_feature_memory_path() {
  local card_file="$1"
  local vault_path="${2:-${OBSIDIAN_VAULT_PATH:-}}"

  if [[ -z "$vault_path" ]]; then
    return 1
  fi

  local feature
  feature=$(parse_frontmatter "$card_file" "feature")

  if [[ -z "$feature" ]]; then
    return 1
  fi

  echo "${vault_path}/condensed memory/features/${feature}.md"
  return 0
}

# ============================================================================
# parse_frontmatter_list()
# ============================================================================
# Extrai os itens de um campo de LISTA do frontmatter YAML, um por linha.
#
# parse_frontmatter() casa só a linha "campo: valor" e devolve vazio quando o
# valor vem nas linhas seguintes — todo card com depends_on em lista YAML
# pareceria sem dependência. Esta função é a correta para depends_on,
# dependents e feature.
#
# Args:
#   $1: Path do arquivo markdown
#   $2: Nome do campo a extrair
#
# Output: um item por linha, na ordem do arquivo. Wikilink é reduzido ao alvo
#         ([[a|b]] → a) e aspas são removidas.
# Return: 0 se o campo existe, 1 se o arquivo não existe ou o campo não existe
#
# Formas aceitas (guidelines/IA best practices.md §8):
#   depends_on:
#     - "[[card-a]]"
#     - card-b
#   depends_on: "[[card-a]]"
#   depends_on: [card-a, card-b]
#
# Exemplo:
#   parse_frontmatter_list "card.md" "depends_on"
# ============================================================================
parse_frontmatter_list() {
  local file="$1"
  local field="$2"

  if [[ ! -f "$file" ]]; then
    return 1
  fi

  awk -v field="$field" '
    function trim(s) { gsub(/^[[:space:]]+/, "", s); gsub(/[[:space:]]+$/, "", s); return s }
    function unquote(s) {
      while (s ~ /^["\047]/) { sub(/^./, "", s) }
      while (s ~ /["\047]$/) { sub(/.$/, "", s) }
      return trim(s)
    }
    function item(raw,   s) {
      s = unquote(trim(raw))
      if (match(s, /\[\[[^]]+\]\]/)) {
        s = substr(s, RSTART + 2, RLENGTH - 4)
        sub(/\|.*$/, "", s)
      }
      s = trim(s)
      if (s != "") { print s }
    }
    BEGIN { in_fm = 0; state = 0; found = 0 }
    /^---[[:space:]]*$/ {
      if (!in_fm) { in_fm = 1; next }
      exit
    }
    !in_fm { next }
    state == 0 && $0 ~ ("^" field ":") {
      found = 1
      line = $0
      sub("^" field ":[[:space:]]*", "", line)
      if (line ~ /^\[/) {
        gsub(/^\[/, "", line)
        gsub(/\][[:space:]]*$/, "", line)
        n = split(line, parts, ",")
        for (i = 1; i <= n; i++) { item(parts[i]) }
        state = 2
      } else if (trim(line) != "") {
        item(line)
        state = 2
      } else {
        state = 1
      }
      next
    }
    state == 1 {
      if ($0 ~ /^[[:space:]]*-[[:space:]]*/) {
        line = $0
        sub(/^[[:space:]]*-[[:space:]]*/, "", line)
        item(line)
        next
      }
      exit
    }
    END { exit(found ? 0 : 1) }
  ' "$file"
}

# ============================================================================
# is_card_path()
# ============================================================================
# Diz se o argumento de card é um caminho de arquivo, para ser lido direto, ou
# um nome, para ser buscado no board.
#
# Caminho = termina em .md (qualquer caixa) e tem separador de pasta (/ ou \)
# ou letra de drive (C:). É a forma que o dashboard copia nas ações.
# Nome, nome com .md e caminho parcial sem .md não são caminho.
#
# Args:
#   $1: Argumento recebido pelo comando
#
# Return: 0 se é caminho, 1 se é nome
#
# Exemplo:
#   is_card_path "C:/vault/board/2.in_progress/projeto/card.md"  → 0
#   is_card_path "card.md"                                       → 1
#   is_card_path "projeto/card"                                  → 1
# ============================================================================
is_card_path() {
  local argument="${1:-}"

  [[ "$argument" == *.[mM][dD] ]] || return 1
  [[ "$argument" == */* || "$argument" == *\\* || "$argument" =~ ^[A-Za-z]: ]]
}

# ============================================================================
# list_board_cards()
# ============================================================================
# Lista os cards de uma pasta de estado do board, recursivamente.
#
# Os cards vivem em subpastas de projeto: board/1.not_started/{projeto}/card.md.
# Listagem não recursiva devolve zero cards num board organizado por projeto.
#
# Args:
#   $1: Estado (0.backlog, 1.not_started, 2.in_progress, 3.in_review, 4.done,
#       5.archived). Omitido ou vazio → todos os estados.
#
# Output: um path absoluto por linha, em ordem alfabética
# Return: 0 se a pasta existe, 1 se OBSIDIAN_VAULT_PATH falta ou a pasta não existe
#
# Exemplo:
#   list_board_cards "1.not_started"
# ============================================================================
list_board_cards() {
  local state="${1:-}"
  local vault="${OBSIDIAN_VAULT_PATH:-}"

  if [[ -z "$vault" ]]; then
    echo "❌ OBSIDIAN_VAULT_PATH não está definido" >&2
    return 1
  fi

  local base="${vault}/board"
  if [[ -n "$state" ]]; then
    base="${base}/${state}"
  fi

  if [[ ! -d "$base" ]]; then
    return 1
  fi

  find "$base" -type f -name '*.md' | LC_ALL=C sort
}

# ============================================================================
# normalize_repo_slug()
# ============================================================================
# Normaliza a URL de um remote git para "host/owner/repo", comparável entre
# cards e clones locais.
#
# Necessário porque o card guarda a URL do remote (git@ ou https) e o clone
# local responde com outra forma da mesma URL: comparar as strings cruas nunca
# casa.
#
# Args:
#   $1: URL do remote (git@github.com:org/repo.git, https://github.com/org/repo, …)
#        ou "Local (sem remote configurado)"
#
# Output: "host/owner/repo" em minúsculas, sem ".git", sem credenciais
# Return: 0 se a entrada tem forma de URL, 1 se está vazia ou não tem host
#
# Exemplo:
#   normalize_repo_slug "git@github.com:leandrohorizon/third-hand.git"
#   → github.com/leandrohorizon/third-hand
# ============================================================================
normalize_repo_slug() {
  local url="${1:-}"

  url="$(printf '%s' "$url" | tr -d '[:space:]')"
  [[ -z "$url" ]] && return 1

  url="${url%.git}"
  url="${url%/}"
  url="${url#git+}"
  url="${url#ssh://}"
  url="${url#https://}"
  url="${url#http://}"
  url="${url#git://}"
  url="${url#git@}"
  url="${url#*@}"
  url="${url/://}"

  [[ "$url" == */*/* ]] || return 1

  printf '%s\n' "$url" | tr '[:upper:]' '[:lower:]'
}

# ============================================================================
# parse_frontmatter()
# ============================================================================
# Extrai campos do frontmatter YAML de um arquivo markdown
#
# Args:
#   $1: Path do arquivo markdown
#   $2: Nome do campo a extrair
#
# Output: Valor do campo (stdout)
# Return: 0 se encontrado, 1 se não encontrado
#
# Exemplo:
#   branch=$(parse_frontmatter "card.md" "branch")
# ============================================================================
parse_frontmatter() {
  local file="$1"
  local field="$2"

  if [[ ! -f "$file" ]]; then
    return 1
  fi

  # Extrai frontmatter (entre --- e ---)
  # Procura linha com "field: value"
  awk -v field="$field" '
    BEGIN { in_frontmatter=0; found=0 }
    /^---$/ {
      if (in_frontmatter == 0) {
        in_frontmatter=1
      } else {
        exit
      }
      next
    }
    in_frontmatter && $0 ~ "^" field ":" {
      sub("^" field ": *", "")
      print
      found=1
      exit
    }
    END { exit !found }
  ' "$file"
}

# ============================================================================
# update_frontmatter()
# ============================================================================
# Atualiza ou adiciona campo no frontmatter YAML
#
# Args:
#   $1: Path do arquivo markdown
#   $2: Nome do campo
#   $3: Novo valor
#
# Comportamento:
# - Se frontmatter existe, atualiza campo (ou adiciona se não existir)
# - Se frontmatter não existe, cria no início do arquivo
#
# Return: 0 se sucesso, 1 se erro
# ============================================================================
update_frontmatter() {
  local file="$1"
  local field="$2"
  local value="$3"

  if [[ ! -f "$file" ]]; then
    echo "❌ Arquivo não encontrado: $file" >&2
    return 1
  fi

  local temp_file="${file}.tmp"

  # Verifica se tem frontmatter
  if head -n 1 "$file" | grep -q "^---$"; then
    # Tem frontmatter - atualiza ou adiciona campo
    awk -v field="$field" -v value="$value" '
      BEGIN { in_frontmatter=0; updated=0 }
      /^---$/ {
        if (in_frontmatter == 0) {
          print
          in_frontmatter=1
        } else {
          if (!updated) {
            print field ": " value
          }
          print
          in_frontmatter=2
        }
        next
      }
      in_frontmatter == 1 && $0 ~ "^" field ":" {
        print field ": " value
        updated=1
        next
      }
      { print }
    ' "$file" > "$temp_file"
  else
    # Não tem frontmatter - criar
    {
      echo "---"
      echo "$field: $value"
      echo "---"
      echo ""
      cat "$file"
    } > "$temp_file"
  fi

  mv "$temp_file" "$file"
  return 0
}

# ============================================================================
# get_git_info()
# ============================================================================
# Retorna informações do repositório git em formato JSON
#
# Output: JSON com campos repo, branch, remote
# Return: 0 se sucesso, 1 se não é repositório git
#
# Exemplo output:
# {
#   "repo": "git@github.com:user/repo.git",
#   "branch": "main",
#   "remote": "origin"
# }
# ============================================================================
get_git_info() {
  if ! git rev-parse --git-dir &>/dev/null; then
    echo "❌ Não é um repositório git" >&2
    return 1
  fi

  local repo
  local branch
  local remote="origin"

  repo=$(git remote get-url origin 2>/dev/null || echo "Local (sem remote configurado)")
  branch=$(git branch --show-current 2>/dev/null || echo "unknown")

  cat <<EOF
{
  "repo": "${repo}",
  "branch": "${branch}",
  "remote": "${remote}"
}
EOF

  return 0
}

# ============================================================================
# Exports para uso em scripts
# ============================================================================
export -f validate_agent_state
export -f parse_frontmatter
export -f parse_frontmatter_list
export -f list_board_cards
export -f normalize_repo_slug
export -f update_frontmatter
export -f get_git_info
export -f get_feature_memory_path
