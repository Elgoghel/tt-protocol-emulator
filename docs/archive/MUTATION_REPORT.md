# Mutation results

Killed 131/131 (100.00%).

Six unmodified controls passed both checks. Each source copy gets one change before the formal block. Every mutant runs Bitwuzla bounded checking (5 clocks for lane/period/codec, 6 for live, 10 for top and chain) and at least one Icarus replay. FAIL denotes an assertion counterexample. A bench name denotes a mismatched row. Compiler and tool failures abort the run. A bounded PASS does not establish correctness. The score applies to this fixed catalog only.

| ID | Module | Injected fault | BMC | Failing benches | Result |
|---:|---|---|---|---|---|
| 1 | chain | disable delayed TX | FAIL | chain | killed |
| 2 | chain | wrong tap | PASS | chain | killed |
| 3 | chain | count falls | PASS | chain | killed |
| 4 | chain | halve replica result | PASS | chain | killed |
| 5 | chain | no deskew correction | PASS | chain | killed |
| 6 | chain | wrong loop pin | PASS | chain | killed |
| 7 | lane | intrusive OE | FAIL | four,up | killed |
| 8 | lane | rewrite witness | PASS | four,up | killed |
| 9 | lane | ignore witness | PASS | four,up | killed |
| 10 | lane | wrong pin edge | FAIL | fast,four | killed |
| 11 | lane | swap queue tail | PASS | fast | killed |
| 12 | lane | drop busy edge | FAIL | fast | killed |
| 13 | lane | late overflow | PASS | fast | killed |
| 14 | lane | early deadline | PASS | fast,four,up | killed |
| 15 | lane | short reload | FAIL | fast | killed |
| 16 | lane | prefetch late | PASS | fast | killed |
| 17 | lane | wrong prediction | PASS | fast | killed |
| 18 | lane | missing squash | PASS | fast | killed |
| 19 | lane | bad CAM tag | FAIL | fast,four,up | killed |
| 20 | lane | skip slot 3 | PASS | fast,four | killed |
| 21 | lane | spec beats CAM | FAIL | fast | killed |
| 22 | lane | false SRAM enable | FAIL | fast | killed |
| 23 | lane | CAM mux | FAIL | fast,four,up | killed |
| 24 | lane | bypass stale bit | PASS | fast | killed |
| 25 | lane | emit on request | PASS | fast | killed |
| 26 | lane | broken CRC | PASS | fast | killed |
| 27 | lane | late busy read | FAIL | fast,four | killed |
| 28 | lane | no bitmap | FAIL | up | killed |
| 29 | lane | off by one bitmap | FAIL | up | killed |
| 30 | lane | negated offset | FAIL | up | killed |
| 31 | lane | wrong sweep state | FAIL | up | killed |
| 32 | lane | ignore enable | FAIL | up | killed |
| 33 | lane | bad base command | FAIL | up | killed |
| 34 | top | WEN unlocked | FAIL | PASS | killed |
| 35 | top | lane broadcast | FAIL | four | killed |
| 36 | top | wrong address | PASS | four,spacing,fast | killed |
| 37 | top | bad SRAM data | PASS | four,spacing,fast | killed |
| 38 | top | stale halt | PASS | four,spacing,up | killed |
| 39 | top | budget overrun | PASS | four,spacing | killed |
| 40 | top | invert feedback | PASS | four,spacing | killed |
| 41 | top | zero counter | PASS | four,spacing,up | killed |
| 42 | top | wrong seed | PASS | four,spacing | killed |
| 43 | top | omit failure count | PASS | four | killed |
| 44 | top | wrong token mask | PASS | fast | killed |
| 45 | top | wrong TX lane | PASS | four | killed |
| 46 | top | bad upper mux | PASS | four | killed |
| 47 | top | pace too slow | PASS | spacing | killed |
| 48 | top | prefix reverse bit | PASS | up | killed |
| 49 | top | wrong prefix count | PASS | up | killed |
| 50 | top | wide disabled | PASS | up | killed |
| 51 | top | Galois feedback | PASS | up | killed |
| 52 | top | wide wrong bit | PASS | up | killed |
| 53 | top | zero wide seed | PASS | up | killed |
| 54 | top | ignore trace arm | PASS | up | killed |
| 55 | top | trace overwrite | PASS | up | killed |
| 56 | top | late freeze | PASS | up | killed |
| 57 | top | missing trigger | PASS | up | killed |
| 58 | top | stuck pointer | PASS | up | killed |
| 59 | top | wrong trace data | PASS | up | killed |
| 60 | top | bad trace read | PASS | up | killed |
| 61 | top | wrong trace slot | PASS | up | killed |
| 62 | top | lost trigger index | PASS | up | killed |
| 63 | top | wrong trace tick | PASS | up | killed |
| 64 | top | wrong mode | PASS | up | killed |
| 65 | top | bad offset index | PASS | up | killed |
| 66 | top | bad coverage bank | PASS | up | killed |
| 67 | period | false lock | FAIL | period | killed |
| 68 | period | glitch passes | PASS | period | killed |
| 69 | period | period plus one | PASS | period | killed |
| 70 | period | age wraps | FAIL | period | killed |
| 71 | period | omit timeout | FAIL | period | killed |
| 72 | period | lost overrun | FAIL | period | killed |
| 73 | period | inverted idle | PASS | period | killed |
| 74 | period | blind to harmonics | PASS | period | killed |
| 75 | period | reject plus one | PASS | period | killed |
| 76 | period | stale clear | FAIL | period | killed |
| 77 | codec | NRZI inverted | PASS | up | killed |
| 78 | codec | no NRZI | PASS | up | killed |
| 79 | codec | Manchester wrong second | PASS | up | killed |
| 80 | codec | no Manchester | PASS | up | killed |
| 81 | codec | unlatched Manchester | PASS | up | killed |
| 82 | codec | RX half swapped | PASS | up | killed |
| 83 | codec | decode toggles | PASS | up | killed |
| 84 | codec | missing insert | PASS | up | killed |
| 85 | codec | early discard | PASS | up | killed |
| 86 | codec | USB wrong threshold | PASS | up | killed |
| 87 | codec | CAN wrong threshold | PASS | up | killed |
| 88 | codec | stuff repeats | PASS | up | killed |
| 89 | codec | no hold | PASS | up | killed |
| 90 | codec | drop RAW | FAIL | up | killed |
| 91 | codec | bad CRC5 | PASS | up | killed |
| 92 | codec | bad CRC8 | PASS | up | killed |
| 93 | codec | bad CRC15 | PASS | up | killed |
| 94 | codec | bad CRC16 | PASS | up | killed |
| 95 | codec | wrong CRC seed | FAIL | up | killed |
| 96 | codec | wrong CRC direction | PASS | up | killed |
| 97 | codec | wrong CRC feedback | PASS | up | killed |
| 98 | codec | corrupt CRC polynomial | FAIL | up | killed |
| 99 | codec | no serial feedback | PASS | up | killed |
| 100 | codec | no TX CRC | FAIL | up | killed |
| 101 | codec | bad edge history | PASS | up | killed |
| 102 | codec | no half toggle | PASS | up | killed |
| 103 | codec | RX Manchester held | PASS | up | killed |
| 104 | codec | initial line low | PASS | up | killed |
| 105 | codec | insert sets error | PASS | up | killed |
| 106 | codec | wrong USB reset | PASS | up | killed |
| 107 | live | wrong CAN polynomial | PASS | live | killed |
| 108 | live | wrong token polynomial | PASS | live | killed |
| 109 | live | wrong USB16 polynomial | PASS | live | killed |
| 110 | live | skip FIFO writes | PASS | live | killed |
| 111 | live | stuck write pointer | PASS | live | killed |
| 112 | live | stuck read pointer | PASS | live | killed |
| 113 | live | one slot only | PASS | live | killed |
| 114 | live | off-by-one pop | PASS | live | killed |
| 115 | live | flip TX order | PASS | live | killed |
| 116 | live | truncate field | PASS | live | killed |
| 117 | live | wrong CAN limit | PASS | live | killed |
| 118 | live | wrong USB limit | PASS | live | killed |
| 119 | live | drop NRZI | FAIL | live | killed |
| 120 | live | corrupt CRC input | PASS | live | killed |
| 121 | live | wrong USB init | PASS | live | killed |
| 122 | live | wrong CAN count | PASS | live | killed |
| 123 | live | wire inversion | FAIL | live | killed |
| 124 | live | no divider | PASS | live | killed |
| 125 | live | no phase decrement | PASS | live | killed |
| 126 | live | no destuff | PASS | live | killed |
| 127 | live | decode inversion | PASS | live | killed |
| 128 | live | bad recovery | FAIL | live | killed |
| 129 | live | sticky idle | PASS | live | killed |
| 130 | live | missing underflow | PASS | live | killed |
| 131 | live | missing overflow | PASS | live | killed |
