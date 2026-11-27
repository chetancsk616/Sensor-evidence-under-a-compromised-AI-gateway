# ESP32 authority behind a compromised gateway

Test plan and expectations: [SPEC.md](SPEC.md).

## Layout
| Path | Module |
|---|---|
| `components/core` | portable C: parsing, messages, state record, freshness, policy, authority pipeline, sensor node, console commands |
| `components/suite` | HMAC and ECDSA over mbedTLS, key routing |
| `components/bsp` | ESP32 hardware: console, storage, actuator, pulse observer, ADC, radio/random, reset timer |
| `firmware/authority`, `firmware/sensor` | the two applications |
| `firmware/selftest` | module tests that run on the chip |
| `tests/host` | module tests, reset injection, fuzzer and simulator (Linux/WSL) |
| `tests/test_host.py` | tests of the laptop tools |
| `host` | operator, gateway scenarios, runner, analysis, exhaustive exploration |

## Test, module by module

    # 1. firmware logic on the PC (WSL; needs gcc)
    wsl -d Ubuntu -- bash tests/host/run.sh --fuzz 100000
    # 2. exhaustive exploration of the compiled logic, and the integration run on the simulator
    wsl -d Ubuntu --cd host -- python3 -B explore.py
    wsl -d Ubuntu --cd host -- python3 -B run.py --sim --tag sil
    # 3. laptop tools (Windows)
    python -m unittest discover -s tests -p "test_*.py"
    # 4. build, then everything that needs the boards
    .\build.ps1
    .\run_hardware.ps1 -Auth COM6 -Sensor COM18

Step 1 must have run before step 2 (it builds the simulator library).

## Wiring
GND to GND; board 2 GPIO25 to board 1 GPIO34; board 1 GPIO25 to board 2 GPIO26.
Flash board 2 first when changing firmware on both.

## Runs
`runs/<time>-<tag>/` holds `manifest.json` (code hashes, seed, board information), `trials.jsonl`
(every attempt) and, after `host/analyze.py`, `results.md`. Continue an interrupted run with
`--resume`.

No eFuse is burned. Keys are test keys, in clear on the laptop and in unencrypted flash.
