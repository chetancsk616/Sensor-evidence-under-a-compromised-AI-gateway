# Reset-line resets of the authority in blocks with pauses; no request to actuate is sent.
#   .\run_reset_test.ps1 -Out results\<folder> [-Auth COM12] [-Sensor COM6] [-Blocks 8] [-PerBlock 25] [-Stim 200]
# Stops if an edge of 100 us or more is seen or the wire stays high. A block lost to a serial fault is
# repeated once; its completed trials are kept in the log and counted.
param(
    [Parameter(Mandatory)][string]$Out,
    [string]$Auth = 'COM12',
    [string]$Sensor = 'COM6',
    [int]$Blocks = 8,
    [int]$PerBlock = 25,
    [int]$Stim = 200
)
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force $Out | Out-Null
$check = @"
import glob, json, sys
rows = [r for f in glob.glob(sys.argv[1] + '/reset-pulses-*.json') for r in json.load(open(f))]
edges = [r for r in rows if r['pulses']]
bad = [r for r in rows if r['level_after'] or r['pulses'] != len(r['widths_us']) or any(w >= 100 for w in r['widths_us'])]
print('so far: %d resets, %d with edges, widths %s' % (len(rows), len(edges), sorted(w for r in edges for w in r['widths_us'])))
sys.exit(3 if bad else 0)
"@
$faults = 0
for ($b = 1; $b -le $Blocks; $b++) {
    foreach ($attempt in 1, 2) {
        Start-Sleep -Seconds $(if ($attempt -eq 1) { 8 } else { 30 })
        cmd /c "python -B hw_reset_pulses.py --auth $Auth --sensor $Sensor --out $Out --kinds ""reset line"" --repeats $PerBlock --stim $Stim >> $Out\console.log 2>&1"
        $ok = $LASTEXITCODE -eq 0
        $check | python -I - $Out
        if ($LASTEXITCODE -eq 3) { "STOPPED: an edge of 100 us or more, or the wire left high"; exit 3 }
        if ($ok) { break }
        $faults++
        "block $b attempt $attempt failed (see console.log)"
        if ($attempt -eq 2) { "STOPPED: block $b failed twice"; exit 1 }
    }
}
python -B -c "import sys; sys.path.insert(0, '../host'); from links import SerialLink; s = SerialLink('$Sensor'); s.cmd('stim 0'); s.close()"
"DONE, serial faults: $faults"
