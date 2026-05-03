# Wrapper for Windows Task Scheduler — runs fetch_eod for today.
# Output goes to logs/eod_<YYYY-MM-DD>.log (one file per calendar day).
#
# Pre-conditions:
#   - Docker postgres (stock_analysis_pg) must be running
#   - backend/.venv must exist with deps installed
#
# Schedule via setup_schedule.bat (one-shot installer).

$ErrorActionPreference = "Stop"

# Resolve paths (this script lives at <repo>/backend/scripts/run_eod.ps1)
$BackendDir = Split-Path -Parent $PSScriptRoot
$RepoRoot   = Split-Path -Parent $BackendDir

Set-Location $BackendDir

$LogDir = Join-Path $RepoRoot "logs"
if (!(Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

$Today   = Get-Date -Format "yyyy-MM-dd"
$LogFile = Join-Path $LogDir "eod_$Today.log"
$Stamp   = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

"=== $Stamp run_eod start ===" | Add-Content $LogFile

$Python = Join-Path $BackendDir ".venv\Scripts\python.exe"
& $Python -m scripts.fetch_eod 2>&1 | Add-Content $LogFile

$ExitCode = $LASTEXITCODE
"=== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') run_eod exit=$ExitCode ===" | Add-Content $LogFile
exit $ExitCode
