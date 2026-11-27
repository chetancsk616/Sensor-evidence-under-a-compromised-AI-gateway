# Sensor evidence under a compromised AI gateway

Can a low-cost microcontroller still make safe actuation decisions when **every message reaches it
through a compromised gateway**?

An ESP32 **authority** decides whether to drive an output. A second ESP32 acts as a **sensor node**
that signs its readings. A laptop plays both the trusted operator and the hostile gateway, which can
read, drop, delay, replay, alter and invent messages, and reset the authority.

No new cryptographic protocol is claimed. This is an implementation study with test keys.

## What is compared

| Choice | Options |
|---|---|
| Source of the sensor value | **A** stated by the gateway · **B** the authority's own ADC · **C** signed by the sensor node |
| Freshness | **F0** none · **F1** counter in RAM · **F2** counter in flash · **F3** single-use challenge (2 s) |
| Commit order | record before acting (default) · record after acting (comparison only) |
| Recovery journal | off · on, with signed receipts |
| Tags | HMAC-SHA-256 · deterministic ECDSA P-256 |

## Main results

Measured on one pair of boards on 2026-11-27. Expected outcomes were written down before the
hardware runs ([system/SPEC.md](system/SPEC.md), including later amendments).

| Test on hardware | Result |
|---|---|
| Attack tests, 184 combinations (5,520 trials) | all as expected |
| The same with ECDSA tags, 148 combinations (1,480 trials) | all as expected |
| Reset during a request, then replay (5,000 trials) | no double pulse in 3,000 trials with F3, or F2 recording before acting; 766 of 2,000 otherwise |
| Signed receipts (250 trials) | correct conclusion every time |
| 3,000 altered requests and 12,000 junk lines | none accepted |
| Median processing time | 0.46–5.53 ms with HMAC, 244–491 ms with ECDSA; flash writes up to 68 ms |

- **A saved reading can be used later.** In design C with F0, F1 or F2, the gateway can keep a true
  "high" reading and pair it with a later command. F3 refuses it. Counters show that a reading is
  new to the authority, not that it is recent.
- **At most once has a price.** Recording before acting can consume a command without running it.
  The journal and signed receipt let the operator find out.
- **Limits of this evidence.** One pair of boards; the sensed quantity is a voltage from the second
  board; no power-loss or physical attacks; keys in unencrypted flash; bounded testing, not a proof.

Module-by-module results and defects found: [system/TEST_REPORT.md](system/TEST_REPORT.md).

## Repository layout

| Path | Content |
|---|---|
| [system/](system/) | **Current implementation**: firmware, tests, experiment runner, results |
| [prototype/](prototype/) | Earlier protocol prototype, kept for the record |
| `firmware/`, `gateway/`, `source_fw/`, [PREREG.md](PREREG.md) | First exploratory pilot (sampling under load, random numbers, crypto cost) |
| [PROTOCOL_DESIGN.md](PROTOCOL_DESIGN.md) | Early design notes |

Data from the older parts are not pooled with the current results.

Inside `system/`:

| Path | Content |
|---|---|
| `components/core` | portable C: messages, state record, freshness, policy, authority, sensor node |
| `components/suite` | HMAC and ECDSA over mbedTLS |
| `components/bsp` | ESP32 hardware layer |
| `firmware/authority`, `firmware/sensor`, `firmware/selftest` | applications and on-chip tests |
| `tests/` | module tests, reset injection, fuzzer, simulator, tests of the laptop tools |
| `host/` | operator, attack scenarios, runner, analysis, exhaustive exploration |

## Hardware

Two original ESP32 development boards, two USB cables and three jumper wires. No other parts.

| Board 1 (authority) | Board 2 (sensor node) | Purpose |
|---|---|---|
| GND | GND | common ground |
| GPIO34 (input) | GPIO25 (output, DAC) | the sensed quantity |
| GPIO25 (output) | GPIO26 (input) | actuation pulse, observed as ground truth |

> **Warnings**
> - The first pilot used **different wiring**. Rewire before using `system/`.
> - **Flash board 2 first** when changing firmware, so two outputs never drive the same wire.
> - **No eFuse is ever burned.** Secure Boot, flash encryption and JTAG disable are irreversible
>   and out of scope.

## Requirements

- Windows with [ESP-IDF 5.3.1](https://docs.espressif.com/projects/esp-idf/en/v5.3.1/esp32/get-started/index.html)
  at `C:\Espressif\frameworks\esp-idf-v5.3.1` (another location: `build.ps1 -Idf`; the other
  scripts assume the default)
- Python 3.11 with `pyserial` and `cryptography`
- WSL or Linux with `gcc` and Python 3 with `cryptography`, for the PC tests
  (another ESP-IDF location: `run.sh --mbedtls`)

## Run the tests

All commands run from the `system/` folder.

### On the PC (no boards needed)

```powershell
# 1. module tests, sanitizers, coverage and fuzzer (run this first: it builds the simulator)
wsl -d Ubuntu -- bash tests/host/run.sh --fuzz 100000

# 2. exhaustive exploration of the compiled logic, then every experiment on the simulator
wsl -d Ubuntu --cd host -- python3 -B explore.py
wsl -d Ubuntu --cd host -- python3 -B run.py --sim --tag sil

# 3. tests of the laptop tools
python -m unittest discover -s tests -p "test_*.py"
```

### On the boards

Find the two serial ports in Device Manager, then replace `COM_A` (board 1) and `COM_B` (board 2).

```powershell
# build all firmware (also creates random test keys on first use)
.\build.ps1

# on-chip tests, a short trial run, then the full run
.\run_hardware.ps1 -Auth COM_A -Sensor COM_B

# one stage only: selftest, smoke or full
.\run_hardware.ps1 -Auth COM_A -Sensor COM_B -Stage smoke

# continue an interrupted full run
.\run_hardware.ps1 -Auth COM_A -Sensor COM_B -Stage full -Resume runs\<folder>

# attack tests with ECDSA tags (after the applications are flashed)
python host\run.py --auth COM_A --sensor COM_B --phases matrix --suite ecdsa --scale 0.3333 --tag hw-ecdsa
```

The full run took about four and a half hours here, and the ECDSA tests about half an hour. Keep
the computer awake and the cables still. Results go to `runs/<time>-<tag>/`; summarise one with
`python host\analyze.py runs\<folder>`.

## Keys and private data

`system/host/keys.py` creates **test keys** that stay in clear on the laptop and in unencrypted
flash. Key files (`keys_local.json`, `keys.h`) and run folders are excluded by `.gitignore`. Do not
commit them, and do not reuse the keys for anything real.
