<#
  Neurosurgery Translation Agent - one-time setup for Windows 11.
  Installs uv (if missing), creates the locked Python 3.12 environment, pre-downloads the Docling layout
  models, and runs the self-test. Safe to re-run.
#>
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

function Test-Cmd($n) { [bool](Get-Command $n -ErrorAction SilentlyContinue) }

if (-not (Test-Cmd uv)) {
    Write-Host "Installing uv with winget..." -ForegroundColor Cyan
    winget install --id astral-sh.uv -e --accept-source-agreements --accept-package-agreements
    $env:Path += ";$env:LOCALAPPDATA\Microsoft\WinGet\Links"
    if (-not (Test-Cmd uv)) {
        $found = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter uv.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($found) { $env:Path += ";$($found.DirectoryName)" }
    }
    if (-not (Test-Cmd uv)) { throw "uv installed but not on PATH yet - open a NEW terminal and re-run scripts\setup.ps1" }
}

# Hugging Face cache on Windows without Developer Mode cannot use symlinks; harmless but noisy.
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

Write-Host "Creating environment (Python 3.12 + locked dependencies)..." -ForegroundColor Cyan
uv sync --extra dev

Write-Host "Pre-downloading Docling layout/table models (about a few hundred MB, first run only)..." -ForegroundColor Cyan
try { uv run docling-tools models download } catch { Write-Warning "Model pre-download failed; Docling will download on first use." }

Write-Host "Self-test..." -ForegroundColor Cyan
uv run python -m pytest -q
Write-Host "`nDone. Next: uv run nsta prepare `"<book>.pdf`" --book <id>" -ForegroundColor Green
Write-Host "Optional: Microsoft Word (or LibreOffice) is only needed for a visual check of the DOCX."
