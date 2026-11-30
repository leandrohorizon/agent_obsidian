# sync-commands.ps1 - Sincroniza comandos do board Kanban para Claude Code e Gemini CLI
# Uso: .\sync-commands.ps1 [claude|gemini|all]
# Destino alternativo (validar sem tocar nos comandos instalados):
#   $env:AGENT_OBSIDIAN_SYNC_HOME = "C:\temp\destino"; .\sync-commands.ps1

param (
    [Parameter(Position = 0)]
    [ValidateSet("claude", "gemini", "all", "help")]
    [string]$TargetAI = "all"
)

# Configuracoes
$SourceDir = Join-Path $PSScriptRoot "commands"
if ($env:AGENT_OBSIDIAN_SYNC_HOME) {
    $HomeDir = $env:AGENT_OBSIDIAN_SYNC_HOME
} else {
    $HomeDir = [System.Environment]::GetFolderPath("UserProfile")
}
$ClaudeTargetDir = Join-Path $HomeDir ".claude\commands"
$GeminiTargetDir = Join-Path $HomeDir ".gemini\commands"
$SkillsTargetDir = Join-Path $HomeDir ".agent_obsidian\skills"

# Campos de frontmatter que so o Claude Code entende: Gemini e skills do VS Code
# recebem o comando sem eles.
$ClaudeOnlyFields = @("model", "context", "agent", "background")

# Comandos que viraram scripts em scripts/: a copia instalada e apagada.
$RetiredCommands = @("get-vault-path", "detect-project", "resolve-card", "init-agent-state")

$DefaultSkillDescription = "Skill do Agent Obsidian para gerenciar o board Kanban em Obsidian."

# Funcao de ajuda
function Show-Help {
    Write-Host "Uso: .\sync-commands.ps1 [opcao]" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Opcoes:"
    Write-Host "  claude    Sincroniza apenas comandos para o Claude Code (.md)"
    Write-Host "  gemini    Sincroniza apenas comandos para o Gemini CLI (.toml)"
    Write-Host "  all       Sincroniza para ambas as plataformas (padrao)"
    Write-Host "  help      Mostra esta mensagem de ajuda"
    Write-Host ""
    Write-Host "AGENT_OBSIDIAN_SYNC_HOME troca a pasta base dos destinos (padrao: perfil do usuario)."
    Write-Host ""
}

if ($TargetAI -eq "help") {
    Show-Help
    exit
}

Write-Host "--- Sincronizando comandos do board Kanban (Alvo: $TargetAI) ---" -ForegroundColor Yellow
Write-Host ""
Write-Host "Origem: $SourceDir"
if ($TargetAI -ne "gemini") { Write-Host "Destino Claude: $ClaudeTargetDir" }
if ($TargetAI -ne "claude") { Write-Host "Destino Gemini: $GeminiTargetDir" }
Write-Host ""

# Criar diretorios de destino se nao existirem
if ($TargetAI -ne "gemini") {
    if (-not (Test-Path $ClaudeTargetDir)) { New-Item -ItemType Directory -Force -Path $ClaudeTargetDir | Out-Null }
}
if ($TargetAI -ne "claude") {
    if (-not (Test-Path $GeminiTargetDir)) { New-Item -ItemType Directory -Force -Path $GeminiTargetDir | Out-Null }
}
if (-not (Test-Path $SkillsTargetDir)) { New-Item -ItemType Directory -Force -Path $SkillsTargetDir | Out-Null }

# Separa o frontmatter (bloco entre o "---" da primeira linha e o "---" seguinte)
# do corpo do comando. Sem frontmatter, Fields vem vazio e Body e o arquivo inteiro.
function Split-Frontmatter {
    param($InputFile)

    $lines = @(Get-Content -Path $InputFile -Encoding UTF8)
    if ($lines.Count -gt 1 -and $lines[0] -eq "---") {
        for ($index = 1; $index -lt $lines.Count; $index++) {
            if ($lines[$index] -eq "---") {
                $fields = if ($index -gt 1) { $lines[1..($index - 1)] } else { @() }
                $start = $index + 1
                while ($start -lt $lines.Count -and [string]::IsNullOrWhiteSpace($lines[$start])) { $start++ }
                $body = if ($start -lt $lines.Count) { $lines[$start..($lines.Count - 1)] } else { @() }
                return @{ Fields = @($fields); Body = @($body) }
            }
        }
    }
    return @{ Fields = @(); Body = $lines }
}

# Campos que o destino entende: tira $ClaudeOnlyFields e os nomes extras, junto
# com as linhas de continuacao (lista YAML, valor em varias linhas).
function Select-PortableFields {
    param($Fields, $ExtraDropped)

    $dropped = $ClaudeOnlyFields + $ExtraDropped
    $skipping = $false
    $kept = @()
    foreach ($line in $Fields) {
        if ($line -match '^([A-Za-z_-]+):') { $skipping = $dropped -contains $Matches[1] }
        if (-not $skipping) { $kept += $line }
    }
    return $kept
}

function Get-FrontmatterValue {
    param($Fields, $Name)

    foreach ($line in $Fields) {
        if ($line -match "^${Name}:\s*(.*)$") { return $Matches[1] }
    }
    return ""
}

# Funcao para converter MD para TOML (formato Gemini)
# A descricao vem da primeira linha do corpo; o frontmatter nao entra no prompt.
# Idempotente: escreve em arquivo temporario e so substitui se o conteudo mudou.
function Convert-MdToToml {
    param($InputFile, $OutputFile)

    $filename = [System.IO.Path]::GetFileNameWithoutExtension($InputFile)
    $lines = (Split-Frontmatter -InputFile $InputFile).Body

    # Extrai descricao (primeira linha limpa)
    $firstLine = if ($lines.Count -gt 0) { $lines[0] } else { "" }
    $description = $firstLine -replace '^# ', '' -replace '^Voc. . um assistente que ', '' -replace '\.$', ''
    $description = $description.Replace('"', '\"')
    if ([string]::IsNullOrWhiteSpace($description)) { $description = $filename }

    # Prepara o conteudo escapando backslashes e aspas triplas
    $content = $lines -join "`n"
    $escapedContent = $content.Replace('\', '\\').Replace('"""', '\"\"\"')

    $toml = "description = `"$description`"`nprompt = `"`"`"`n$escapedContent`n`"`"`"`n"
    $tmpFile = "$OutputFile.tmp"
    Set-Content -Path $tmpFile -Value $toml -Encoding UTF8

    # So substitui se o conteudo mudou
    if ((Test-Path $OutputFile) -and (Get-FileHash $tmpFile).Hash -eq (Get-FileHash $OutputFile).Hash) {
        Remove-Item -Path $tmpFile -Force
        return $false  # inalterado
    }
    Move-Item -Path $tmpFile -Destination $OutputFile -Force
    return $true  # atualizado
}

# Funcao para converter MD para SKILL.md (formato VS Code)
# Estrutura esperada:
#   skills/
#   ├── skill1/
#   │   └── SKILL.md
# Cada SKILL.md precisa de frontmatter YAML com `name` (lowercase, hifens/numeros)
# exatamente igual ao nome da pasta, num unico bloco "---": o frontmatter do
# comando e mesclado a ele, sem os campos de $ClaudeOnlyFields.
# Idempotente: escreve em arquivo temporario e so substitui se o conteudo mudou.
function Convert-ToSkill {
    param($InputFile, $OutputFile, $SkillName)

    $parts = Split-Frontmatter -InputFile $InputFile
    $description = Get-FrontmatterValue -Fields $parts.Fields -Name "description"
    if ([string]::IsNullOrWhiteSpace($description)) { $description = $DefaultSkillDescription }

    $header = @("---", "name: $SkillName", "description: $description")
    $header += Select-PortableFields -Fields $parts.Fields -ExtraDropped @("name", "description")
    $header += "---"
    $frontmatter = ($header -join "`n") + "`n`n"

    $body = ($parts.Body -join "`n").TrimEnd()
    $newContent = $frontmatter + $body + "`n"

    # Escrever em arquivo temporario
    $tmpFile = "$OutputFile.tmp"
    [System.IO.File]::WriteAllText($tmpFile, $newContent, [System.Text.UTF8Encoding]::new($false))

    # So substitui se o conteudo mudou
    if ((Test-Path $OutputFile) -and (Get-FileHash $tmpFile).Hash -eq (Get-FileHash $OutputFile).Hash) {
        Remove-Item -Path $tmpFile -Force
        return $false  # inalterado
    }
    Move-Item -Path $tmpFile -Destination $OutputFile -Force
    return $true  # atualizado
}

# Funcao para sincronizar a pasta lib/ (common.sh) para um destino
function Sync-Lib {
    param($DestinationLib)

    $srcLib = Join-Path $SourceDir "lib"
    if (Test-Path $srcLib) {
        New-Item -ItemType Directory -Force -Path $DestinationLib | Out-Null
        Get-ChildItem -Path $srcLib -File | ForEach-Object {
            $dstFile = Join-Path $DestinationLib $_.Name
            if ((Test-Path $dstFile) -and (Get-FileHash $_.FullName).Hash -eq (Get-FileHash $dstFile).Hash) {
                return  # inalterado
            }
            Copy-Item -Path $_.FullName -Destination $dstFile -Force
            $script:syncedLib++
        }
    }
}

# Apaga as copias instaladas dos comandos de $RetiredCommands.
function Remove-RetiredCommands {
    foreach ($name in $RetiredCommands) {
        $installed = @()
        if ($TargetAI -ne "gemini") { $installed += Join-Path $ClaudeTargetDir "$name.md" }
        if ($TargetAI -ne "claude") { $installed += Join-Path $GeminiTargetDir "$name.toml" }
        $skillDir = Join-Path $SkillsTargetDir $name
        $installed += Join-Path $skillDir "SKILL.md"

        foreach ($path in $installed) {
            if (Test-Path $path) {
                Remove-Item -Path $path -Force
                $script:removedRetired++
            }
        }

        if ((Test-Path $skillDir) -and -not (Get-ChildItem -Path $skillDir -Force)) {
            Remove-Item -Path $skillDir -Force
        }
    }
}

$files = Get-ChildItem -Path $SourceDir -Filter "*.md"
Write-Host "Encontrados $($files.Count) comandos para processar" -ForegroundColor Cyan
Write-Host ""

$syncedClaude = 0
$syncedGemini = 0
$syncedSkills = 0
$syncedLib = 0
$removedRetired = 0

foreach ($file in $files) {
    $baseName = $file.BaseName

    # --- Claude Sync (.md) ---
    if ($TargetAI -ne "gemini") {
        $targetPath = Join-Path $ClaudeTargetDir $file.Name
        if ((Test-Path $targetPath) -and (Get-FileHash $file.FullName).Hash -eq (Get-FileHash $targetPath).Hash) {
            # inalterado
        } else {
            Copy-Item -Path $file.FullName -Destination $targetPath -Force
            $syncedClaude++
        }
    }

    # --- Gemini Sync (.toml) ---
    if ($TargetAI -ne "claude") {
        $targetPath = Join-Path $GeminiTargetDir "$baseName.toml"
        if (Convert-MdToToml -InputFile $file.FullName -OutputFile $targetPath) {
            $syncedGemini++
        }
    }

    # --- VS Code Skills Sync (SKILL.md) ---
    # Validar nome da skill (lowercase, hifens/numeros)
    if ($baseName -match '^[a-z0-9]+(-[a-z0-9]+)*$') {
        $skillDir = Join-Path $SkillsTargetDir $baseName
        $skillFile = Join-Path $skillDir "SKILL.md"
        New-Item -ItemType Directory -Path $skillDir -Force | Out-Null
        if (Convert-ToSkill -InputFile $file.FullName -OutputFile $skillFile -SkillName $baseName) {
            $syncedSkills++
        }
    }

    Write-Host "  OK: $baseName" -ForegroundColor Green
}

# --- Sincronizar lib/ (common.sh) para destinos ---
if ($TargetAI -ne "gemini") {
    Sync-Lib -DestinationLib (Join-Path $ClaudeTargetDir "lib")
}
Sync-Lib -DestinationLib (Join-Path $SkillsTargetDir "lib")

Remove-RetiredCommands

Write-Host ""
Write-Host "Sincronizacao concluida!" -ForegroundColor Green
Write-Host ""
Write-Host "Resumo:"
if ($TargetAI -ne "gemini") { Write-Host "  - Claude Code: $syncedClaude arquivos atualizados/copiados" }
if ($TargetAI -ne "claude") { Write-Host "  - Gemini CLI: $syncedGemini arquivos (.toml) gerados" }
Write-Host "  - VS Code Skills: $syncedSkills skills (SKILL.md) geradas em $SkillsTargetDir"
Write-Host "  - lib/ (common.sh) sincronizados: $syncedLib"
Write-Host "  - Comandos aposentados removidos: $removedRetired"
Write-Host ""
Write-Host "Comandos prontos!"
if ($TargetAI -ne "gemini") { Write-Host "   Claude: Use /start-card, /work-on-card, etc." }
if ($TargetAI -ne "claude") { Write-Host "   Gemini: Use /start-card, /work-on-card, etc. (Dica: /commands reload)" }
Write-Host "   VS Code: Skills disponiveis em ~/.agent_obsidian/skills/"
Write-Host ""
