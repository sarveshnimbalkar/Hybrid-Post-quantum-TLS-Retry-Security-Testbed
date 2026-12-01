param(
    [ValidateSet('Test','Evaluate','Recovery','M1')][string]$Mode = 'Test',
    [ValidateRange(1,3)][int]$Bound = 1,
    [ValidateRange(1,3)][int]$Repeats = 1,
    [string]$Python = 'C:/msys64/mingw64/bin/python.exe'
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Python interpreter unavailable: $Python" }
$taskExitCode = 1
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    switch ($Mode) {
        'Test' { & $Python -m unittest discover -s pqc_model -t . -v }
        'Evaluate' { & $Python -m pqc_model.evaluate_v1 --bound $Bound --repeats $Repeats }
        'Recovery' { & $Python -m pqc_model.controller --recovery }
        'M1' { & $Python -m pqc_model.demo }
    }
    $taskExitCode = $LASTEXITCODE
} finally { Pop-Location }
exit $taskExitCode
