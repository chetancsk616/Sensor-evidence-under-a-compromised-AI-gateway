# Build (and flash, when a port is given) the authority-board apps for an ESP32-S3 with ESP-IDF 5.3.1.
# The sensor node stays an original ESP32 (it needs a DAC) and is built with build.ps1.
#   .\build_s3.ps1                                   build both
#   .\build_s3.ps1 -App authority -Port COM7         build and flash one
# Output and settings go to firmware\<app>\build\esp32s3; the ESP32 build is left alone.
param(
    [ValidateSet('authority', 'selftest', 'all')][string]$App = 'all',
    [string]$Port,
    [string]$Idf = 'C:\Espressif\frameworks\esp-idf-v5.3.1'
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if ($Port -and $App -eq 'all') { throw 'Choose one -App when flashing.' }

python "$root\host\keys.py"
if ($LASTEXITCODE -ne 0) { throw 'key generation failed' }

$apps = if ($App -eq 'all') { 'authority', 'selftest' } else { , $App }
$failed = @()
foreach ($a in $apps) {
    $dir = "$root\firmware\$a"
    $out = "$dir\build\esp32s3"
    New-Item -ItemType Directory -Force "$dir\build" | Out-Null
    $log = "$dir\build\build_esp32s3.log"
    $idfArgs = "-B build/esp32s3 -D IDF_TARGET=esp32s3 -D SDKCONFIG=build/esp32s3/sdkconfig " +
               "-D SDKCONFIG_DEFAULTS=sdkconfig.s3.defaults " + $(if ($Port) { "-p $Port build flash" } else { 'build' })
    Write-Host "== $a (esp32s3)"
    cmd /c "cd /d `"$dir`" && call `"$Idf\export.bat`" >nul 2>&1 && (idf.py $idfArgs) > `"$log`" 2>&1"
    if ($LASTEXITCODE -ne 0) {
        $failed += $a
        Select-String -Path $log -Pattern 'error:|undefined reference|FAILED|fatal' | Select-Object -First 25 | ForEach-Object Line
    } else {
        Select-String -Path $log -Pattern 'warning:.*(system[\/](components|firmware))|binary size|Hash of data verified|^MAC:' | Select-Object -First 8 | ForEach-Object Line
    }
}
if ($failed) { Write-Host "FAILED: $($failed -join ', ')"; exit 1 }
Write-Host 'BUILD OK'
