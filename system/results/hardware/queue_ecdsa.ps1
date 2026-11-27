# Waits for the main run to finish, then runs the ECDSA attack matrix (SPEC.md, amendment 2).
$root = Split-Path (Split-Path $PSScriptRoot)
$main = [int](Get-Content "$PSScriptRoot\full_run.pid")
Wait-Process -Id $main -ErrorAction SilentlyContinue
if (-not (Select-String -Path "$PSScriptRoot\full_run.log" -Pattern '^DONE ' -Quiet)) {
    'main run did not finish; ECDSA matrix not started' | Set-Content "$PSScriptRoot\ecdsa_run.log"
    exit 1
}
Set-Location $root
python -B -u host\run.py --auth COM15 --sensor COM6 --phases matrix --suite ecdsa --scale 0.3333 --tag hw-ecdsa > "$PSScriptRoot\ecdsa_run.log" 2> "$PSScriptRoot\ecdsa_run.err.log"
