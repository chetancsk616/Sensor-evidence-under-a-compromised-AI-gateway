# Measured delays beside the generated ones

Lateness: delay above the smallest seen so far (growing 1 ms per 10 s), per boot or session, in ms. Round-trip data cannot be split into one-way delays.

| Source | Messages | Sessions | Median | 95% | 99% | 99.9% | Above the F2 limit alone |
|---|---|---|---|---|---|---|---|
| Generated here: operator command | 85,601 | 1 | 46 | 172 | 294 | 598 | 0.02% |
| Generated here: sensor reading | 85,601 | 1 | 9 | 51 | 105 | 411 | 0.01% |
| EdgeSec ESP32 over Wi-Fi, 1 m from access point (one way) | 10,814 | 3 | 1 | 21 | 85 | 303 | 0.03% |
| EdgeSec ESP32 over Wi-Fi, weak signal (one way) | 9,022 | 3 | 5 | 2308 | 16616 | 47224 | 7.10% |
| EdgeSec ESP32 over Wi-Fi, busy hotspot (one way) | 8,827 | 3 | 6 | 251 | 425 | 866 | 0.07% |
| EdgeSec ESP32 over Wi-Fi, repeated power cuts (one way) | 1,968 | 62 | 1 | 10 | 69 | 217 | 0.00% |
| Telerobot, small messages, same machine (round trip) | 3,978,091 | 1 | 6 | 9 | 11 | 14 | 0.00% |
| Telerobot, small messages, across a network (round trip) | 3,512,221 | 8 | 7 | 35 | 68 | 260 | 0.00% |

Lateness at which one feature alone exceeds the veto threshold (ms): F2: command 1662, reading 1125; F3: command 2441, reading 1599. The last column uses 1125 ms.
