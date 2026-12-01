# Publica commands/*.md como Agent Skills: ver scripts/sync_skills.py.
# Uso: .\sync-commands.ps1 [claude|copilot|agents|all] [--remove-legacy]
& python (Join-Path $PSScriptRoot "scripts\sync_skills.py") @args
exit $LASTEXITCODE
