# Build the firmware apps with ESP-IDF 5.3.1, and flash them when ports are given.
#   .\build.ps1                                          build all three
#   .\build.ps1 -App authority -Port COM6                build and flash one
param(
    [ValidateSet('authority', 'sensor', 'selftest', 'all')][string]$App = 'all',
    [string]$Port,
    [string]$Idf = 'C:\Espressif\frameworks\esp-idf-v5.3.1'
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if ($Port -and $App -eq 'all') { throw 'Choose one -App when flashing.' }

python "$root\host\keys.py"
if ($LASTEXITCODE -ne 0) { throw 'key generation failed' }

$apps = if ($App -eq 'all') { 'sensor', 'authority', 'selftest' } else { , $App }
$failed = @()
foreach ($a in $apps) {
    $dir = "$root\firmware\$a"
    $log = "$dir\build.log"
    # -p is a global idf.py option, so it goes before the actions.
    $idfArgs = if ($Port) { "-p $Port build flash" } else { 'build' }
    $set = if (Test-Path "$dir\sdkconfig") { '' } else { 'idf.py set-target esp32 && ' }
    Write-Host "== $a"
    cmd /c "cd /d `"$dir`" && call `"$Idf\export.bat`" >nul 2>&1 && (${set}idf.py $idfArgs) > `"$log`" 2>&1"
    if ($LASTEXITCODE -ne 0) {
        $failed += $a
        Select-String -Path $log -Pattern 'error:|undefined reference|FAILED|fatal' | Select-Object -First 25 | ForEach-Object Line
    } else {
        Select-String -Path $log -Pattern 'warning:.*(system[\\/](components|firmware))|binary size|Hash of data verified' | Select-Object -First 8 | ForEach-Object Line
    }
}
if ($failed) { Write-Host "FAILED: $($failed -join ', ')"; exit 1 }
Write-Host 'BUILD OK'
