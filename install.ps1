# Instala ou atualiza o agent_obsidian e o plugin do dashboard: ver scripts/install.py.
# Uso: .\install.ps1 [--yes] [--dry-run]
& python (Join-Path $PSScriptRoot "scripts\install.py") @args
exit $LASTEXITCODE
