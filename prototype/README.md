# Prototype: ESP32 authority behind a compromised gateway

Design, threat model and pre-registered expectations: [SPEC.md](SPEC.md).

## Layout
- `common/proto_util.h` shared parsing, HMAC and serial helpers
- `authority_fw/` board 1: verifies requests and drives the actuation pin
- `sensor_fw/` board 2: signs sensor readings, sets the physical quantity, observes pulses
- `host/` key generation, operator, gateway attacks (`run_tests.py`), `analyze_proto.py`
- `runs/` one folder per run: `manifest.json`, `trials.jsonl`, `results.md`

## Wiring
GND-GND; board 2 GPIO25 to board 1 GPIO34; board 1 GPIO25 to board 2 GPIO26.

## Build and flash (ESP-IDF 5.3.1)
    python host/gen_keys.py
    cd sensor_fw    && idf.py set-target esp32 && idf.py -p <board2 port> build flash
    cd authority_fw && idf.py set-target esp32 && idf.py -p <board1 port> build flash

**Order matters on the third wire.** Flash board 2 first when switching to the prototype. When
going back to the pilot firmware, flash board 1 (`../firmware`) first, then `../source_fw`.

## Run
    python host/run_tests.py --auth COM15 --sensor COM6
    python host/analyze_proto.py runs/<folder>

An interrupted run continues with `--resume runs/<folder>`.

No eFuse is burned. Keys are test keys held in clear on the laptop and in unencrypted flash.
