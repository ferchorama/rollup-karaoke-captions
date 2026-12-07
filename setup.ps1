# Windows entry point. Installs uv (user-space) if needed, then runs scripts/bootstrap.py.
# No admin rights, no PATH edits, no system packages.
#
# Everything installs into <work>\.rollup-env\<skill>, where <work> is the folder
# you run this from (the project folder, with your source assets) - never inside
# the skill folder. Override with -Work <project> or pin the env with -EnvHome <dir>
# / ROLLUP_ENV_HOME / ROLLUP_WORK_DIR.
param(
  [string]$Work = $env:ROLLUP_WORK_DIR,
  [string]$EnvHome = $env:ROLLUP_ENV_HOME
)
$ErrorActionPreference = "Stop"
$Skill = $PSScriptRoot
$Slug = (Split-Path $Skill -Leaf) -replace '^rollup-', ''
if (-not $Work) { $Work = (Get-Location).Path }
$Work = (Resolve-Path $Work).Path
if (-not $EnvHome) { $EnvHome = Join-Path $Work ".rollup-env\$Slug" }
$EnvHome = [System.IO.Path]::GetFullPath($EnvHome)
if ($EnvHome.TrimEnd('\').StartsWith($Skill.TrimEnd('\'), 'OrdinalIgnoreCase')) {
  throw "[setup] refusing to install inside the skill folder ($EnvHome). Run setup from your project folder, or pass -Work <project> / -EnvHome <dir>."
}
New-Item -ItemType Directory -Force -Path $EnvHome | Out-Null
$EnvHome = (Resolve-Path $EnvHome).Path
$env:ROLLUP_ENV_HOME = $EnvHome
$env:ROLLUP_WORK_DIR = $Work
Write-Host "[setup] env folder: $EnvHome"

$Tools = Join-Path $EnvHome "tools"
$UvDir = Join-Path $Tools "uv"
$uv = Join-Path $UvDir "uv.exe"
if (-not (Test-Path $uv)) {
  $sys = Get-Command uv -ErrorAction SilentlyContinue
  if ($sys) { $uv = $sys.Source }
  else {
    Write-Host "[setup] installing uv into $UvDir"
    New-Item -ItemType Directory -Force -Path $UvDir | Out-Null
    $env:UV_INSTALL_DIR = $UvDir
    $env:UV_NO_MODIFY_PATH = "1"
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    $uv = Join-Path $UvDir "uv.exe"
    if (-not (Test-Path $uv)) { throw "uv install finished but $uv is missing" }
  }
}
$env:UV_CACHE_DIR = Join-Path $EnvHome "cache\uv"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $EnvHome "python"
$env:UV_LINK_MODE = "hardlink"
$env:UV_PROJECT_ENVIRONMENT = Join-Path $EnvHome "venv"
$env:HF_HOME = Join-Path $EnvHome "hf"
New-Item -ItemType Directory -Force -Path $env:UV_CACHE_DIR, $env:UV_PYTHON_INSTALL_DIR | Out-Null
& $uv run --python 3.12 --python-preference only-managed --no-project -- "$Skill\scripts\bootstrap.py" @args
exit $LASTEXITCODE
