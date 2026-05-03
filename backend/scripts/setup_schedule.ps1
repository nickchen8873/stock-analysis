# Install (or refresh) two Windows scheduled tasks for EOD data fetch.
#
#   Stock EOD 1600 main         - main job (after market close)
#   Stock EOD 2000 backup  - retry if 16:00 had transient errors
#
# Re-running is safe; /F overwrites existing tasks.
# Run from any working directory:
#   powershell -NoProfile -ExecutionPolicy Bypass -File backend\scripts\setup_schedule.ps1

$ErrorActionPreference = "Stop"

$Ps1 = Join-Path $PSScriptRoot "run_eod.ps1"
if (!(Test-Path $Ps1)) {
    Write-Error "run_eod.ps1 not found at $Ps1"
    exit 1
}

$Tr = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Ps1`""

function Install-Eod-Task {
    param([string]$Name, [string]$Time)
    Write-Host "Installing '$Name' (daily $Time) ..."
    schtasks /create /tn $Name /tr $Tr /sc daily /st $Time /f | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to install '$Name'"
        exit 1
    }
}

Install-Eod-Task -Name "Stock EOD 1600 main" -Time "16:00"
Install-Eod-Task -Name "Stock EOD 2000 backup" -Time "20:00"

Write-Host ""
Write-Host "Done. Verify:"
Write-Host "  schtasks /query /tn `"Stock EOD 1600 main`""
Write-Host "  schtasks /query /tn `"Stock EOD 2000 backup`""
Write-Host ""
Write-Host "Logs land in: $((Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path)\logs\"
Write-Host "Run-as account is the current user; Docker Postgres must be running at fire time."
