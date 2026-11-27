# Pilot pre-registration

Freeze this file before the first real batch. `run_batch.py` stores its SHA-256 in each
batch's `manifest.json`, so any later edit is detectable. Record changes under
"Amendments" with a date and a reason; do not silently edit.

## Question
Can gateway-controlled network activity change what a directly-wired ESP32 authority
observes from its own sensor path (timing, availability, value noise), and can a reset
reopen a freshness/replay window?

## Setup (fixed)
- Board: ESP32-D0WD-V3 rev v3.1, ESP-IDF v5.3.1, 240 MHz, FreeRTOS tick 1 kHz, Wi-Fi power save off.
- Gateway: Windows 11 laptop. Wi-Fi: one 2.4 GHz access point, fixed channel (record it).
- Sensor path: constant DC level from board 2's DAC (about 1.65 V) on ADC1 (GPIO34). Positive control: second DAC level on ADC2 (GPIO25).
- Sampling: 1 kHz and (secondary) 100 Hz, 30 s per run, sampling task pinned to core 1, priority 5.
  Repeat the whole design with the sampling task on core 0.
- Logging goes over USB serial after the run; never over Wi-Fi during a run.

## Hypotheses
- H1 (baseline A): a gateway that supplies the sensor value can make the authority accept any forged value. (Expected: 100%; this validates the harness, not a finding.)
- H2: gateway load (UDP echo, TCP sink, mixed) changes direct-sampling timing, availability or noise relative to Wi-Fi-idle.
- H3: with no entropy source enabled, `esp_random()` output right after reset repeats or is otherwise predictable.
- H4: a RAM-counter or NVS-counter freshness design accepts a replay after a gateway-induced reset; a fresh random-nonce design does not (needs H3 to be false).

## Design
- Unit of analysis: the run (not the sample). 30 runs per condition minimum.
- Conditions (E1, ADC1): wifi_off, wifi_idle (baseline), udp_load, tcp_load, optionally mixed_load.
- E2 (ADC2): same conditions. Interference here is the documented ADC2/Wi-Fi conflict and is the POSITIVE CONTROL.
- Condition order randomized per batch (seed recorded). 300 s idle warm-up before the first run.
- Load: UDP 500 packets/s x 256 B (echoed by the board), TCP 1 KiB chunks as fast as the link allows.
  Windows `ping` cannot generate load and is not used. MQTT bursts are not used at this stage.

## Metrics (per run)
- p99 and p99.9 of the inter-sample interval divided by the nominal period (`p99_ratio`, `p999_ratio`).
  p99.9 was added because the offline self-test showed p99 misses late events rarer than about 1% of samples.
- fraction of intervals longer than 2x the period (`late_frac`)
- ADC read-failure rate (`fail_rate`)
- standard deviation of the raw 12-bit value (`raw_std`)

## Tests
Two-sided Mann-Whitney U per metric against the baseline, Holm-corrected across conditions;
Cliff's delta as the effect size. Statistical significance alone never raises a flag.

## Practical thresholds (proposals; confirm or change BEFORE the first batch)
- P1 timing: median `p99_ratio` OR median `p999_ratio` of a condition >= 2x the baseline median.
- P2 availability: any run with read failures where the baseline had none.
- P3 noise: median `raw_std` >= 2x the baseline median (baseline floored at 0.5 LSB).
- E3: any repeated 32-bit word or repeated 16-word sequence across >= 100 resets
  (ideal-RNG expectation for ~1,600 words is about 0.0003 repeats).
- E4: replay accepted in any run.

## Decision rules
- P1, P2 or P3 raised for an ADC1 condition, or E3/E4 raised: the interference is real and
  not an artefact of the ADC2 conflict -> proceed to Architecture C and the full comparison.
- Flags only on ADC2: documented conflict only -> footnote, no contribution.
- No flag anywhere: direct sensing is practically independent of the gateway on this
  hardware -> stop and pivot to the LLM-to-MCU protocol evaluation.

## Known weaknesses
One constant analog source is not a real sensor; one AP and channel; own load generator may
add artefacts (run an idle condition from the same laptop); no physical or fault-injection
attacks; E4/E6 need the credential protocol, which is not implemented yet.

## Amendments
- 2026-11-26, DEVIATION from the decision rules: at the researcher's request the full prototype (Architecture C and the A/B/C comparison, including E4 and E6) is built and tested now, before the confirmatory E1 re-collection. It has its own pre-registration in prototype/SPEC.md.
- Before any data was collected: added p99.9 metric and made P1 trigger on p99 or p99.9 (see Metrics). Reason: offline synthetic test showed a p99-only rule missed late events near 1% of samples.
- Before any data was collected: the analog source is board 2's on-chip DAC instead of a resistor divider (no resistors available). Reason: hardware availability. Consequence: the source has DAC noise and is itself an ESP32.
- Before any data was collected: the first batch launch produced no data (every run failed with ESP_ERR_NO_MEM because a 120 KB sample buffer could not be allocated with Wi-Fi on). Fixed by allocating the buffer once at boot; sample format, metrics and thresholds unchanged. Failed manifests are kept in runs/_failed_nomem/.
- 2026-11-26, AFTER seeing data from batches 20261126-025632 (E1, core 1) and 20261126-042949 (E2, partial): the laptop stopped delivering load partway through E1, two early E1 load runs had the board radio off, and the runner detected neither. E1 as collected does not meet its conditions and is to be re-collected in full; the E2 load runs delivered no load. Added run-validity criteria for NEW batches: radio state matches the condition before and after; the board answers a UDP probe before and after radio-on runs; UDP load >= 5000 echoed packets; TCP load >= 1,000,000 bytes; invalid runs are retried (max 3 attempts); the batch aborts after 5 invalid runs in a row. Metrics, tests and thresholds P1-P3 are unchanged. Any re-analysis of the old runs restricted to delivered load is post hoc and exploratory.
