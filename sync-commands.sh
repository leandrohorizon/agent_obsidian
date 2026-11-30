#!/bin/bash

# Script para sincronizar comandos do board Kanban para Claude Code e Gemini CLI
# Uso: ./sync-commands.sh [claude|gemini|all]
# Destino alternativo (validar sem tocar nos comandos instalados):
#   AGENT_OBSIDIAN_SYNC_HOME=/tmp/destino ./sync-commands.sh

set -e

# Configurações
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/commands"
SYNC_HOME="${AGENT_OBSIDIAN_SYNC_HOME:-$HOME}"
CLAUDE_TARGET_DIR="$SYNC_HOME/.claude/commands"
GEMINI_TARGET_DIR="$SYNC_HOME/.gemini/commands"
SKILLS_TARGET_DIR="$SYNC_HOME/.agent_obsidian/skills"
TARGET_AI="${1:-all}" # claude, gemini, ou all (padrão)

# Campos de frontmatter que só o Claude Code entende: Gemini e skills do VS Code
# recebem o comando sem eles.
CLAUDE_ONLY_FIELDS="model context agent background"

# Comandos que viraram scripts em scripts/: a cópia instalada é apagada.
RETIRED_COMMANDS="get-vault-path detect-project resolve-card init-agent-state"

DEFAULT_SKILL_DESCRIPTION="Skill do Agent Obsidian para gerenciar o board Kanban em Obsidian."

# Função de ajuda
show_help() {
    echo "Uso: ./sync-commands.sh [opção]"
    echo ""
    echo "Opções:"
    echo "  claude    Sincroniza apenas comandos para o Claude Code (.md)"
    echo "  gemini    Sincroniza apenas comandos para o Gemini CLI (.toml)"
    echo "  all       Sincroniza para ambas as plataformas (padrão)"
    echo "  help      Mostra esta mensagem de ajuda"
    echo ""
    echo "AGENT_OBSIDIAN_SYNC_HOME troca a pasta base dos destinos (padrão: \$HOME)."
    echo ""
}

if [ "$TARGET_AI" == "help" ] || [ "$TARGET_AI" == "--help" ] || [ "$TARGET_AI" == "-h" ]; then
    show_help
    exit 0
fi

# Validação do argumento
if [[ ! "$TARGET_AI" =~ ^(claude|gemini|all)$ ]]; then
    echo "❌ Erro: Opção inválida '$TARGET_AI'"
    show_help
    exit 1
fi

echo "🔄 Sincronizando comandos do board Kanban (Alvo: $TARGET_AI)..."
echo ""
echo "📂 Origem: $SOURCE_DIR"
[ "$TARGET_AI" != "gemini" ] && echo "📂 Destino Claude: $CLAUDE_TARGET_DIR"
[ "$TARGET_AI" != "claude" ] && echo "📂 Destino Gemini: $GEMINI_TARGET_DIR"
echo ""

# Criar diretórios de destino se não existirem
[ "$TARGET_AI" != "gemini" ] && mkdir -p "$CLAUDE_TARGET_DIR"
[ "$TARGET_AI" != "claude" ] && mkdir -p "$GEMINI_TARGET_DIR"
mkdir -p "$SKILLS_TARGET_DIR"

# Contar arquivos
total_files=$(find "$SOURCE_DIR" -maxdepth 1 -name "*.md" | wc -l | tr -d ' ')
echo "📋 Encontrados $total_files comandos para processar"
echo ""

# Frontmatter do comando: bloco entre o "---" da primeira linha e o "---" seguinte.
has_frontmatter() {
    [ "$(head -n 1 "$1" | tr -d '\r')" = "---" ]
}

frontmatter_lines() {
    has_frontmatter "$1" || return 0
    awk 'NR == 1 { next } { sub(/\r$/, "") } /^---$/ { exit } { print }' "$1"
}

# Corpo do comando, sem o frontmatter e sem as linhas em branco que o seguem.
body_lines() {
    if ! has_frontmatter "$1"; then
        cat "$1"
        return
    fi
    awk 'NR == 1 { next }
         !closed { line = $0; sub(/\r$/, "", line); if (line == "---") closed = 1; next }
         !started && /^\r?$/ { next }
         { started = 1; print }' "$1"
}

# Campos que o destino entende: tira CLAUDE_ONLY_FIELDS e os nomes extras em $2,
# junto com as linhas de continuação (lista YAML, valor em várias linhas).
portable_fields() {
    frontmatter_lines "$1" | awk -v dropped="$CLAUDE_ONLY_FIELDS $2" '
        BEGIN { count = split(dropped, names, " "); for (i = 1; i <= count; i++) drop[names[i]] = 1 }
        /^[A-Za-z_-]+:/ { key = $0; sub(/:.*/, "", key); skipping = (key in drop) }
        !skipping { print }'
}

frontmatter_value() {
    frontmatter_lines "$1" | sed -n "s/^$2:[[:space:]]*//p" | head -n 1
}

# Função para converter MD para TOML (formato Gemini)
# A descrição vem da primeira linha do corpo; o frontmatter não entra no prompt.
# Idempotente: escreve em arquivo temporário e só substitui se o conteúdo mudou.
convert_to_toml() {
    local input_file="$1"
    local output_file="$2"
    local filename=$(basename "$input_file" .md)
    local tmp_file="${output_file}.tmp"

    local description=$(body_lines "$input_file" | head -n 1 | tr -d '\r' | sed -E 's/^# //; s/^Você é um assistente que //; s/\.$//; s/"/\\"/g')
    [ -z "$description" ] && description="$filename"

    # Cria o arquivo TOML temporário
    echo "description = \"$description\"" > "$tmp_file"
    echo "prompt = \"\"\"" >> "$tmp_file"
    # Escapa backslashes e aspas triplas
    body_lines "$input_file" | sed 's/\\/\\\\/g; s/"""/\\"\\"\\"/g' >> "$tmp_file"
    echo "\"\"\"" >> "$tmp_file"

    # Só substitui se o conteúdo mudou
    if [ -f "$output_file" ] && cmp -s "$tmp_file" "$output_file"; then
        rm -f "$tmp_file"
        return 1  # inalterado
    fi
    mv -f "$tmp_file" "$output_file"
    return 0  # atualizado
}

# Função para converter MD para SKILL.md (formato VS Code)
# Estrutura esperada:
#   skills/
#   ├── skill1/
#   │   └── SKILL.md
# Cada SKILL.md precisa de frontmatter YAML com `name` (lowercase, hífens/números)
# exatamente igual ao nome da pasta, num único bloco "---": o frontmatter do
# comando é mesclado a ele, sem os campos de CLAUDE_ONLY_FIELDS.
# Idempotente: escreve em arquivo temporário e só substitui se o conteúdo mudou.
convert_to_skill() {
    local input_file="$1"
    local output_file="$2"
    local skill_name="$3"
    local tmp_file="${output_file}.tmp"

    local description=$(frontmatter_value "$input_file" description)
    [ -z "$description" ] && description="$DEFAULT_SKILL_DESCRIPTION"
    {
        echo "---"
        echo "name: $skill_name"
        echo "description: $description"
        portable_fields "$input_file" "name description"
        echo "---"
        echo ""
        body_lines "$input_file"
        echo ""
    } > "$tmp_file"

    # Só substitui se o conteúdo mudou
    if [ -f "$output_file" ] && cmp -s "$tmp_file" "$output_file"; then
        rm -f "$tmp_file"
        return 1  # inalterado
    fi
    mv -f "$tmp_file" "$output_file"
    return 0  # atualizado
}

# Função para sincronizar a pasta lib/ (common.sh) para um destino
sync_lib() {
    local src_lib="$SOURCE_DIR/lib"
    local dst_lib="$1"

    if [ -d "$src_lib" ]; then
        mkdir -p "$dst_lib"
        for lib_file in "$src_lib"/*; do
            if [ -f "$lib_file" ]; then
                local lib_name=$(basename "$lib_file")
                local dst_file="$dst_lib/$lib_name"
                if [ -f "$dst_file" ] && cmp -s "$lib_file" "$dst_file"; then
                    continue  # inalterado
                fi
                cp "$lib_file" "$dst_file"
                synced_lib=$((synced_lib + 1))
            fi
        done
    fi
}

# Apaga as cópias instaladas dos comandos de RETIRED_COMMANDS.
remove_retired_commands() {
    local name
    for name in $RETIRED_COMMANDS; do
        if [ "$TARGET_AI" != "gemini" ] && [ -f "$CLAUDE_TARGET_DIR/$name.md" ]; then
            rm -f "$CLAUDE_TARGET_DIR/$name.md"
            removed_retired=$((removed_retired + 1))
        fi
        if [ "$TARGET_AI" != "claude" ] && [ -f "$GEMINI_TARGET_DIR/$name.toml" ]; then
            rm -f "$GEMINI_TARGET_DIR/$name.toml"
            removed_retired=$((removed_retired + 1))
        fi
        if [ -f "$SKILLS_TARGET_DIR/$name/SKILL.md" ]; then
            rm -f "$SKILLS_TARGET_DIR/$name/SKILL.md"
            rmdir "$SKILLS_TARGET_DIR/$name" 2>/dev/null || true
            removed_retired=$((removed_retired + 1))
        fi
    done
}

synced_claude=0
synced_gemini=0
synced_skills=0
synced_lib=0
removed_retired=0

for file in "$SOURCE_DIR"/*.md; do
    if [ -f "$file" ]; then
        filename=$(basename "$file")
        base_name="${filename%.md}"

        # --- Claude Sync (.md) ---
        if [ "$TARGET_AI" != "gemini" ]; then
            target_claude="$CLAUDE_TARGET_DIR/$filename"
            if [ -f "$target_claude" ]; then
                if ! cmp -s "$file" "$target_claude"; then
                    cp "$file" "$target_claude"
                    synced_claude=$((synced_claude + 1))
                fi
            else
                cp "$file" "$target_claude"
                synced_claude=$((synced_claude + 1))
            fi
        fi

        # --- Gemini Sync (.toml) ---
        if [ "$TARGET_AI" != "claude" ]; then
            target_gemini="$GEMINI_TARGET_DIR/$base_name.toml"
            if convert_to_toml "$file" "$target_gemini"; then
                synced_gemini=$((synced_gemini + 1))
            fi
        fi

        # --- VS Code Skills Sync (SKILL.md) ---
        # Validar nome da skill (lowercase, hífens/números)
        if [[ "$base_name" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
            skill_dir="$SKILLS_TARGET_DIR/$base_name"
            skill_file="$skill_dir/SKILL.md"
            mkdir -p "$skill_dir"
            if convert_to_skill "$file" "$skill_file" "$base_name"; then
                synced_skills=$((synced_skills + 1))
            fi
        fi

        echo "  ✅ Processado: $base_name"
    fi
done

# --- Sincronizar lib/ (common.sh) para destinos ---
if [ "$TARGET_AI" != "gemini" ]; then
    sync_lib "$CLAUDE_TARGET_DIR/lib"
fi
sync_lib "$SKILLS_TARGET_DIR/lib"

remove_retired_commands

echo ""
echo "✅ Sincronização concluída!"
echo ""
echo "📊 Resumo:"
[ "$TARGET_AI" != "gemini" ] && echo "  - Claude Code: $synced_claude arquivos atualizados/copiados"
[ "$TARGET_AI" != "claude" ] && echo "  - Gemini CLI: $synced_gemini arquivos (.toml) gerados"
echo "  - VS Code Skills: $synced_skills skills (SKILL.md) geradas em $SKILLS_TARGET_DIR"
echo "  - lib/ (common.sh) sincronizados: $synced_lib"
echo "  - Comandos aposentados removidos: $removed_retired"
echo ""
echo "💡 Comandos prontos!"
[ "$TARGET_AI" != "gemini" ] && echo "   Claude: Use /start-card, /work-on-card, etc."
[ "$TARGET_AI" != "claude" ] && echo "   Gemini: Use /start-card, /work-on-card, etc. (Dica: /commands reload)"
echo "   VS Code: Skills disponíveis em ~/.agent_obsidian/skills/"
echo ""
