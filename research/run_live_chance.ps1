# Daily experimental smog-day chance: pull low-cost sensors, run the model, copy into the site.
#   .\run_live_chance.ps1            full run (pull + model + copy), for manual use
#   .\run_live_chance.ps1 -SyncOnly  copy only; Windows Task Scheduler ("Smog Replay live chance")
#                                    runs this at 09:45 and 14:45 PKT, after the Claude app's scheduled
#                                    task "smog-chance-daily" has run the model at 09:00 and 14:00.
param([switch]$SyncOnly)
$ErrorActionPreference = 'Stop'
$site = $PSScriptRoot
$research = (Resolve-Path (Join-Path $site '..\..\..\Research\pm25-conformal')).Path
$logDir = Join-Path $site 'logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir 'live-chance.log'

function Write-Log($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Add-Content -Path $log -Encoding utf8 }
function Invoke-Step($label, $workdir, [string[]]$pyArgs) {
    Write-Log "START $label"
    Push-Location $workdir
    try {
        $out = & python @pyArgs 2>&1 | Out-String
        $code = $LASTEXITCODE
    } finally { Pop-Location }
    if ($out.Trim()) { Add-Content -Path $log -Value $out.TrimEnd() -Encoding utf8 }
    if ($code -ne 0) { throw "$label failed with exit code $code" }
    Write-Log "OK    $label"
}

try {
    if ($SyncOnly) {
        Write-Log '=== copy-only run ==='
        $failed = $false
        # Independent steps: one failing must not skip the other.
        try { Invoke-Step 'copy into site' $site @('sync_live_chance.py') } catch { Write-Log "FAIL  $($_.Exception.Message)"; $failed = $true }
        if ($failed) { exit 1 } else { exit 0 }
    }
    Write-Log '=== run begins ==='
    foreach ($city in 'islamabad', 'lahore', 'karachi', 'peshawar') {
        # One city's pull failing should not stop the others; the model omits cities with stale inputs.
        try { Invoke-Step "pull $city" $research @('live/pull_lowcost.py', '--city', $city) }
        catch { Write-Log "WARN  $($_.Exception.Message)" }
    }
    Invoke-Step 'live inference' $research @('live/live_inference.py')
    Invoke-Step 'copy into site' $site @('sync_live_chance.py')
    Write-Log '=== run done ==='
    exit 0
} catch {
    Write-Log "FAIL  $($_.Exception.Message)"
    Write-Log '=== run failed; the site keeps the previous chance ==='
    exit 1
}
