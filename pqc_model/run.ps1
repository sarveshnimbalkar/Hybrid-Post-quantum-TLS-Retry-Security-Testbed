param(
    [ValidateSet('Test','Evaluate','Recovery','M1')][string]$Mode = 'Test',
    [ValidateRange(1,3)][int]$Bound = 1,
    [ValidateRange(1,3)][int]$Repeats = 1,
    [string]$Python = $env:PQC_PYTHON
)
$ErrorActionPreference = 'Stop'
if (-not $Python) {
    # Select an installed interpreter without assuming a drive or MSYS location.
    foreach ($name in @('python3', 'python')) {
        $candidate = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($candidate -and $candidate.Source -notmatch '\\WindowsApps\\') {
            $Python = $candidate.Source
            break
        }
    }
}
if (-not $Python) { throw 'Set PQC_PYTHON or pass -Python with a TLS-capable interpreter path.' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Python interpreter unavailable: $Python" }
$taskExitCode = 1
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    switch ($Mode) {
        'Test' { & $Python -B scripts/check_suite.py }
        'Evaluate' { & $Python -m pqc_model.evaluate_v1 --bound $Bound --repeats $Repeats }
        'Recovery' { & $Python -m pqc_model.controller --recovery }
        'M1' { & $Python -m pqc_model.demo }
    }
    $taskExitCode = $LASTEXITCODE
} finally { Pop-Location }
exit $taskExitCode
