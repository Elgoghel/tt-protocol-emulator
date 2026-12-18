# Mutation results

Killed 100/100 (100.00%).

Four unmodified controls passed both checks. Each source copy gets one change before the formal block. Every mutant runs Bitwuzla bounded checking (5 clocks for lane/period/codec, 10 for top) and at least one Icarus replay. FAIL denotes an assertion counterexample. A bench name denotes a mismatched row. Compiler and tool failures abort the run. A bounded PASS does not establish correctness. The score applies to this fixed catalog only.

| ID | Module | Injected fault | BMC | Failing benches | Result |
|---:|---|---|---|---|---|
| 1 | lane | intrusive OE | FAIL | four,up | killed |
| 2 | lane | rewrite witness | PASS | four,up | killed |
| 3 | lane | ignore witness | PASS | four,up | killed |
| 4 | lane | wrong pin edge | FAIL | fast,four | killed |
| 5 | lane | swap queue tail | PASS | fast | killed |
| 6 | lane | drop busy edge | FAIL | fast | killed |
| 7 | lane | late overflow | PASS | fast | killed |
| 8 | lane | early deadline | PASS | fast,four,up | killed |
| 9 | lane | short reload | FAIL | fast | killed |
| 10 | lane | prefetch late | PASS | fast | killed |
| 11 | lane | wrong prediction | PASS | fast | killed |
| 12 | lane | missing squash | PASS | fast | killed |
| 13 | lane | bad CAM tag | FAIL | fast,four,up | killed |
| 14 | lane | skip slot 3 | PASS | fast,four | killed |
| 15 | lane | spec beats CAM | FAIL | fast | killed |
| 16 | lane | false SRAM enable | FAIL | fast | killed |
| 17 | lane | CAM mux | FAIL | fast,four,up | killed |
| 18 | lane | bypass stale bit | PASS | fast | killed |
| 19 | lane | emit on request | PASS | fast | killed |
| 20 | lane | broken CRC | PASS | fast | killed |
| 21 | lane | late busy read | FAIL | fast,four | killed |
| 22 | lane | no bitmap | FAIL | up | killed |
| 23 | lane | off by one bitmap | FAIL | up | killed |
| 24 | lane | negated offset | FAIL | up | killed |
| 25 | lane | wrong sweep state | FAIL | up | killed |
| 26 | lane | ignore enable | FAIL | up | killed |
| 27 | lane | bad base command | FAIL | up | killed |
| 28 | top | WEN unlocked | FAIL | PASS | killed |
| 29 | top | lane broadcast | FAIL | four | killed |
| 30 | top | wrong address | PASS | four,spacing,fast | killed |
| 31 | top | bad SRAM data | PASS | four,spacing,fast | killed |
| 32 | top | stale halt | PASS | four,spacing,up | killed |
| 33 | top | budget overrun | PASS | four,spacing | killed |
| 34 | top | invert feedback | PASS | four,spacing | killed |
| 35 | top | zero counter | PASS | four,spacing,up | killed |
| 36 | top | wrong seed | PASS | four,spacing | killed |
| 37 | top | omit failure count | PASS | four | killed |
| 38 | top | wrong token mask | PASS | fast | killed |
| 39 | top | wrong TX lane | PASS | four | killed |
| 40 | top | bad upper mux | PASS | four | killed |
| 41 | top | pace too slow | PASS | spacing | killed |
| 42 | top | prefix reverse bit | FAIL | up | killed |
| 43 | top | wrong prefix count | PASS | up | killed |
| 44 | top | wide disabled | PASS | up | killed |
| 45 | top | Galois feedback | PASS | up | killed |
| 46 | top | wide wrong bit | PASS | up | killed |
| 47 | top | zero wide seed | PASS | up | killed |
| 48 | top | ignore trace arm | PASS | up | killed |
| 49 | top | trace overwrite | PASS | up | killed |
| 50 | top | late freeze | PASS | up | killed |
| 51 | top | missing trigger | PASS | up | killed |
| 52 | top | stuck pointer | PASS | up | killed |
| 53 | top | wrong trace data | PASS | up | killed |
| 54 | top | bad trace read | PASS | up | killed |
| 55 | top | wrong trace slot | PASS | up | killed |
| 56 | top | lost trigger index | PASS | up | killed |
| 57 | top | wrong trace tick | PASS | up | killed |
| 58 | top | wrong mode | PASS | up | killed |
| 59 | top | bad offset index | PASS | up | killed |
| 60 | top | bad coverage bank | PASS | up | killed |
| 61 | period | false lock | FAIL | period | killed |
| 62 | period | glitch passes | PASS | period | killed |
| 63 | period | period plus one | PASS | period | killed |
| 64 | period | age wraps | FAIL | period | killed |
| 65 | period | omit timeout | FAIL | period | killed |
| 66 | period | lost overrun | FAIL | period | killed |
| 67 | period | inverted idle | PASS | period | killed |
| 68 | period | blind to harmonics | PASS | period | killed |
| 69 | period | reject plus one | PASS | period | killed |
| 70 | period | stale clear | FAIL | period | killed |
| 71 | codec | NRZI inverted | PASS | up | killed |
| 72 | codec | no NRZI | PASS | up | killed |
| 73 | codec | Manchester wrong second | PASS | up | killed |
| 74 | codec | no Manchester | PASS | up | killed |
| 75 | codec | unlatched Manchester | PASS | up | killed |
| 76 | codec | RX half swapped | PASS | up | killed |
| 77 | codec | decode toggles | PASS | up | killed |
| 78 | codec | missing insert | PASS | up | killed |
| 79 | codec | early discard | PASS | up | killed |
| 80 | codec | USB wrong threshold | PASS | up | killed |
| 81 | codec | CAN wrong threshold | PASS | up | killed |
| 82 | codec | stuff repeats | PASS | up | killed |
| 83 | codec | no hold | PASS | up | killed |
| 84 | codec | drop RAW | FAIL | up | killed |
| 85 | codec | bad CRC5 | PASS | up | killed |
| 86 | codec | bad CRC8 | PASS | up | killed |
| 87 | codec | bad CRC15 | PASS | up | killed |
| 88 | codec | bad CRC16 | PASS | up | killed |
| 89 | codec | wrong CRC seed | FAIL | up | killed |
| 90 | codec | wrong CRC direction | PASS | up | killed |
| 91 | codec | wrong CRC feedback | PASS | up | killed |
| 92 | codec | corrupt CRC polynomial | FAIL | up | killed |
| 93 | codec | no serial feedback | PASS | up | killed |
| 94 | codec | no TX CRC | FAIL | up | killed |
| 95 | codec | bad edge history | PASS | up | killed |
| 96 | codec | no half toggle | PASS | up | killed |
| 97 | codec | RX Manchester held | PASS | up | killed |
| 98 | codec | initial line low | PASS | up | killed |
| 99 | codec | insert sets error | PASS | up | killed |
| 100 | codec | wrong USB reset | PASS | up | killed |
