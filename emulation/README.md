# ESP32 emulation (QEMU)

Runs the authority and sensor firmware on two emulated ESP32 chips; the PC plays operator and gateway.

## Windows setup (not yet tested on Windows)
In the ESP-IDF 5.3.1 terminal:

    python %IDF_PATH%\tools\idf_tools.py install qemu-xtensa
    %IDF_PATH%\export.bat
    cd emulation
    python make_emu.py
    python emu_check.py

In PowerShell use `$env:IDF_PATH` and `export.ps1`.

## Changes in the emulation copy (in `work/`, originals untouched)
- Wi-Fi is not started. Random numbers are not true random.
- The sensor reading is set by the PC instead of the ADC.

## What this does not show
Not hardware results. No timing or flash-speed measurements, no analog behaviour, no actuation wire
(the check reads the authority's decision, not a pulse).

## Checked so far (Linux, 2026-12-23)
8 of 8 cases as expected: with challenges, fresh accepted; replay, low value and a 3 s held reading refused.
With a stored counter, replay and low value refused, and the 3 s held reading accepted.
These are smoke tests, one trial each, not experiment results.
