# E4 / E6 protocol design (PROPOSAL, nothing implemented)

Purpose: the minimum credential/message protocol needed to test H1 (gateway-supplied value is accepted)
and H4 (does a reset reopen a replay window?). It is a test vehicle, not a claimed new protocol.
Pre-register thresholds for E4/E6 in PREREG.md (as an amendment) before implementing.

## Parties
- **Operator**: holds the long-term key offline. Not the gateway.
- **Gateway** (laptop): fully compromised. Relays, replays, drops, delays and forges anything; can trigger resets.
- **Authority** (board on COM6): verifies, decides, actuates. Holds the verification key.
- **Source node** (board on COM18): constant DAC source today; later a signing sensor node (architecture C).

## Primitive choice (from E5 measurements)
HMAC-SHA-256 on 64 B takes ~145 us; ECDSA P-256 verify takes ~234 ms with mbedTLS. Start with a
device-bound HMAC key (pre-shared, test key, stored in RAM/NVS: **not secret against physical access**).
Public-key signatures are a later variant if the operator and gateway must not share a key with the device.

## Messages
Action request, built by the operator or by the (compromised) gateway:
`{device_id, action, magnitude, max_duration_ms, freshness_field, tag}`, where `tag = HMAC(K, all other fields)`.
The device enforces the bounds in the message **and** its own hard-coded absolute limits, so a valid token
cannot exceed device policy (bounded authorisation).

## Freshness variants (the experimental variable)
| ID | Mechanism | Expected behaviour |
|---|---|---|
| F0 | none | accepts any replay (control) |
| F1 | counter in RAM | counter restarts at 0 after reset, so old messages become valid again |
| F2 | counter in NVS (persisted) | survives reset; costs a flash write per accepted message; fails only if NVS is erased (physical or an exposed erase command) |
| F3 | device nonce: authority sends `esp_random()` challenge, request must echo it | replay fails because the challenge is new, **only if the nonce has real entropy**: ESP-IDF documents application-stage output as pseudo-random unless the radio or `bootloader_random_enable()` is active, so enable one before generating nonces. E3 (no repeats in 100 RTS resets) does not establish entropy |

## E4: replay after reset
1. Operator obtains a valid message under each variant; the gateway records it.
2. Gateway replays it: (a) with no reset, (b) after software restart, (c) after RTS reset, (d) after power cycle.
3. Record accept/reject. N >= 30 trials per variant x reset type. Success criterion pre-registered: any accept is a flag.
4. Also record: verification latency, extra RAM, flash writes per message (F2), and message size.

## E6: gateway-mediated baseline (architecture A)
Gateway supplies the sensor value over the network; authority accepts any value (H1 expected 100%).
Then architecture B: authority reads its own ADC; gateway-supplied values are ignored. Report the forged-value acceptance rate for each.

## Actuation (to be decided)
A GPIO output pulse with enforced maximum width; observed by a second board input so the effect is measured, not assumed.
Needs one more jumper wire. No LED or resistor is required.

## What this does not cover
Physical attacks, key extraction from flash (no flash encryption; eFuses are never burned here), and sensor truthfulness.

## Decisions needed from you
1. Approve HMAC with a test key for the first pass (public-key variant later)?
2. Which reset types to include (power cycle needs you to unplug the board, or I can only do RTS and software resets)?
3. Actuation: a GPIO pulse observed by board 2 (one extra wire), or log-only?
