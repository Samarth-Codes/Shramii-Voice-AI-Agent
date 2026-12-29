# Dot-source in a fresh PowerShell. Only this session inherits these paths.
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
foreach ($part in 'tmp','cache','appdata','bin') {
    New-Item -ItemType Directory -Force -Path ".local\$part" | Out-Null
}
$env:TEMP = $env:TMP = $env:TMPDIR = "$root\.local\tmp"
$env:PIP_CACHE_DIR = "$root\.local\pip"
$env:PYTHONPYCACHEPREFIX = "$root\.local\pycache"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
$env:XDG_CACHE_HOME = "$root\.local\cache"
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PATH = "$root\.venv\Scripts;$root\.local\bin\pgsql\bin;" + $env:PATH
$env:APPDATA = $env:LOCALAPPDATA = "$root\.local\appdata"
$env:HOME = $env:USERPROFILE = "$root\.local"
