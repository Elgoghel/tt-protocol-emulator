# Mutation results

Killed 45/45 (100.00%).

Three unmodified controls passed both checks. Each source copy gets one change before the formal block. Every mutant runs Bitwuzla bounded checking (5 clocks for lane/period, 10 for top) and at least one Icarus replay. FAIL denotes an assertion counterexample. A bench name denotes a mismatched row. Compiler and tool failures abort the run. A bounded PASS does not establish correctness. The score applies to this fixed catalog only.

| ID | Module | Injected fault | BMC | Failing benches | Result |
|---:|---|---|---|---|---|
| 1 | lane | intrusive OE | FAIL | four | killed |
| 2 | lane | rewrite witness | PASS | four | killed |
| 3 | lane | ignore witness | FAIL | four | killed |
| 4 | lane | wrong pin edge | FAIL | fast,four | killed |
| 5 | lane | swap queue tail | PASS | fast | killed |
| 6 | lane | drop busy edge | FAIL | fast | killed |
| 7 | lane | late overflow | PASS | fast | killed |
| 8 | lane | early deadline | PASS | fast,four | killed |
| 9 | lane | short reload | FAIL | fast | killed |
| 10 | lane | prefetch late | PASS | fast | killed |
| 11 | lane | wrong prediction | PASS | fast | killed |
| 12 | lane | missing squash | PASS | fast | killed |
| 13 | lane | bad CAM tag | FAIL | fast,four | killed |
| 14 | lane | skip slot 3 | PASS | fast,four | killed |
| 15 | lane | spec beats CAM | PASS | fast | killed |
| 16 | lane | false SRAM enable | FAIL | fast | killed |
| 17 | lane | CAM mux | FAIL | fast,four | killed |
| 18 | lane | bypass stale bit | PASS | fast | killed |
| 19 | lane | emit on request | PASS | fast | killed |
| 20 | lane | broken CRC | PASS | fast | killed |
| 21 | lane | late busy read | FAIL | fast,four | killed |
| 22 | top | WEN unlocked | FAIL | PASS | killed |
| 23 | top | lane broadcast | FAIL | four | killed |
| 24 | top | wrong address | PASS | four,spacing,fast | killed |
| 25 | top | bad SRAM data | PASS | four,spacing,fast | killed |
| 26 | top | stale halt | PASS | four,spacing | killed |
| 27 | top | budget overrun | PASS | four,spacing | killed |
| 28 | top | invert feedback | PASS | four,spacing | killed |
| 29 | top | zero counter | PASS | four,spacing | killed |
| 30 | top | wrong seed | PASS | four,spacing | killed |
| 31 | top | omit failure count | PASS | four | killed |
| 32 | top | wrong token mask | PASS | fast | killed |
| 33 | top | wrong TX lane | PASS | four | killed |
| 34 | top | bad upper mux | PASS | four | killed |
| 35 | top | pace too slow | PASS | spacing | killed |
| 36 | period | false lock | FAIL | period | killed |
| 37 | period | glitch passes | PASS | period | killed |
| 38 | period | period plus one | PASS | period | killed |
| 39 | period | age wraps | FAIL | period | killed |
| 40 | period | omit timeout | FAIL | period | killed |
| 41 | period | lost overrun | FAIL | period | killed |
| 42 | period | inverted idle | PASS | period | killed |
| 43 | period | blind to harmonics | PASS | period | killed |
| 44 | period | reject plus one | PASS | period | killed |
| 45 | period | stale clear | FAIL | period | killed |
