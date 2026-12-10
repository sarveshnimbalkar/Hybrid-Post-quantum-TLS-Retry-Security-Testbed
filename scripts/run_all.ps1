param(
    [string]$Python = $env:PQC_PYTHON,
    [string]$Curl = $env:PQC_CURL,
    [string]$OpenSSL = $env:PQC_OPENSSL,
    [ValidateRange(1,3)][int]$Bound = 1,
    [ValidateRange(1,3)][int]$Repeats = 1,
    [switch]$NoOpen
)
$ErrorActionPreference = 'Stop'
$taskExit = 1
$projectRoot = Split-Path -Parent $PSScriptRoot
$transcribing = $false
$originalTools = @{}
foreach ($name in @('PQC_PYTHON', 'PQC_CURL', 'PQC_OPENSSL')) {
    $originalTools[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
Push-Location $projectRoot
try {
    if (-not $Python) {
        foreach ($name in @('python3', 'python')) {
            $candidate = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($candidate -and $candidate.Source -notmatch '\\WindowsApps\\') {
                $Python = $candidate.Source
                break
            }
        }
    }
    if (-not $Python) { throw 'Set PQC_PYTHON or pass -Python with a TLS-capable interpreter path. See docs/REPRODUCIBILITY.md.' }
    foreach ($tool in @($Python, $Curl, $OpenSSL) | Where-Object { $_ }) {
        if (-not (Test-Path -LiteralPath $tool -PathType Leaf)) {
            throw "Tool unavailable: $tool. Pass -Python, -Curl and -OpenSSL with your installed executable paths."
        }
    }
    $env:PQC_PYTHON = (Resolve-Path -LiteralPath $Python).Path
    if ($Curl) { $env:PQC_CURL = (Resolve-Path -LiteralPath $Curl).Path }
    if ($OpenSSL) { $env:PQC_OPENSSL = (Resolve-Path -LiteralPath $OpenSSL).Path }
    $runRoot = Join-Path $projectRoot ('artifacts/all-in-one/' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $runRoot | Out-Null
    Start-Transcript -Path (Join-Path $runRoot 'console.log') | Out-Null
    $transcribing = $true

    function Invoke-ProjectStage {
        param([string]$Label, [string[]]$Arguments)
        Write-Host "`n=== $Label ===" -ForegroundColor Cyan
        & $env:PQC_PYTHON @Arguments
        if ($LASTEXITCODE -ne 0) { throw "$Label failed (exit $LASTEXITCODE). See $runRoot/console.log" }
    }

    Invoke-ProjectStage 'Core/model tests' @('-B', 'scripts/check_suite.py')
    Invoke-ProjectStage 'Archived legacy tests' @('-B', 'scripts/check_suite.py', '--legacy')
    Invoke-ProjectStage 'Posthoc analysis tests' @('-B', 'scripts/check_suite.py', '--analysis')
    $campaign = Join-Path $runRoot 'campaign'
    Invoke-ProjectStage 'Live curl campaign' @('-B', '-m', 'pqc_model.evaluate_v1', '--bound', "$Bound", '--repeats', "$Repeats", '--output', $campaign)
    Invoke-ProjectStage 'Campaign acceptance check' @('-B', 'scripts/check_suite.py', '--campaign', (Join-Path $campaign 'summary.json'))
    $report = Join-Path $campaign 'report.html'
    Write-Host "`nAll requested gates passed. Report: $report" -ForegroundColor Green
    Write-Host 'Scope: three test suites and the bounded v1 curl campaign; no new Go/Java matrix, quality-tool or paper checks.'
    $taskExit = 0
    if (-not $NoOpen) {
        try { Invoke-Item -LiteralPath $report }
        catch { Write-Warning "Checks passed, but report could not open automatically: $report" }
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
} finally {
    if ($transcribing) { Stop-Transcript | Out-Null }
    foreach ($name in $originalTools.Keys) {
        [Environment]::SetEnvironmentVariable($name, $originalTools[$name], 'Process')
    }
    Pop-Location
}
exit $taskExit
