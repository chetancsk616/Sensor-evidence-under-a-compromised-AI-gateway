# Everything that needs the two boards, in order. Stops at the first failing stage.
#   .\run_hardware.ps1 -Auth COM6 -Sensor COM18
#   .\run_hardware.ps1 -Auth COM6 -Sensor COM18 -Stage selftest      # module tests on the chips only
#   .\run_hardware.ps1 -Auth COM6 -Sensor COM18 -Stage smoke         # short end-to-end check
#   .\run_hardware.ps1 -Auth COM6 -Sensor COM18 -Stage full -Resume runs\<folder>
param(
    [Parameter(Mandatory)][string]$Auth,
    [Parameter(Mandatory)][string]$Sensor,
    [ValidateSet('selftest', 'smoke', 'full', 'all')][string]$Stage = 'all',
    [string]$Resume
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

function Invoke-Step([string]$What, [scriptblock]$Do) {
    Write-Host "`n=== $What"
    & $Do
    if ($LASTEXITCODE -ne 0) { Write-Host "STOPPED at: $What"; exit 1 }
}

# Board 2 is always flashed first, so two outputs can never drive the same wire.
if ($Stage -in 'selftest', 'all') {
    Invoke-Step 'flash module tests to board 2' { & "$root\build.ps1" -App selftest -Port $Sensor }
    Invoke-Step 'module tests on board 2' { python "$root\host\selftest.py" --port $Sensor --out "$root\results\hardware\selftest_board2" }
    Invoke-Step 'flash module tests to board 1' { & "$root\build.ps1" -App selftest -Port $Auth }
    Invoke-Step 'module tests on board 1' { python "$root\host\selftest.py" --port $Auth --out "$root\results\hardware\selftest_board1" }
}
if ($Stage -ne 'selftest') {
    if (-not $Resume) {
        Invoke-Step 'flash sensor node (board 2)' { & "$root\build.ps1" -App sensor -Port $Sensor }
        Invoke-Step 'flash authority (board 1)' { & "$root\build.ps1" -App authority -Port $Auth }
    }
}
if ($Stage -in 'smoke', 'all') {
    Invoke-Step 'smoke run (a few trials of every experiment)' {
        python "$root\host\run.py" --auth $Auth --sensor $Sensor --tag hw-smoke --scale 0.01
    }
}
if ($Stage -in 'full', 'all') {
    if ($Resume) {
        Invoke-Step 'resume full run' { python "$root\host\run.py" --auth $Auth --sensor $Sensor --resume $Resume }
    } else {
        Invoke-Step 'full run' { python "$root\host\run.py" --auth $Auth --sensor $Sensor --tag hw-full }
    }
    $last = if ($Resume) { $Resume } else { (Get-ChildItem "$root\runs" -Directory -Filter '*-hw-full' | Sort-Object Name | Select-Object -Last 1).FullName }
    Invoke-Step 'analyse' { python "$root\host\analyze.py" $last | Out-Null }
    Write-Host "Results: $last\results.md"
}
