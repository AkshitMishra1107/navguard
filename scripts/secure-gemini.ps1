param([string]$Model = '')
# Compatibility entry point. The terminal prompt replaces the graphical form.
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'setup-gemini.ps1') -Model $Model
