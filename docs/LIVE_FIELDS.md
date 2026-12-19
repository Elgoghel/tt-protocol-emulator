# Slice 8 protected fields

Lane 0 can serialize host bytes independently of the SRAM instruction stream. Configure the lane for drive, disable vector play and bank 0 recording, and issue STOP before changing the format. Oracle mode still inhibits OE. The registered stream is also observable on the EQ peer input. There is no external receive-to-transmit interception path.

| Bank 0 CSR | Access | Meaning |
|---|---|---|
| 47 | stopped write | Bit 7 selects USB. Bits 6 through 0 count unstuffed data bits, 1–127. Zero disables the bridge. |
| 48 | stopped write | Divider minus one. 59 gives 1 Mbit/s and 39 gives 1.5 Mbit/s at 60 MHz. |
| 49 | read | Done, sticky FIFO or loopback error, started, FIFO space, emitted this cycle, line, two-bit occupancy, MSB first. |
| 50 | running write | Push one byte into a dedicated two-entry FIFO, bit 0 first. |
| 51 | read | Most recent eight destuffed loopback bits. Newest in bit 7. |

Issue GO and then write the first byte. Serialization starts on the next rising clock after the first completed write. Each symbol occupies divider plus one clocks. A full FIFO rejects a write even if its head pops that cycle. An empty read during a frame or an overflow latches an error and stops the serializer. The last partial byte may remain in the FIFO after completion. STOP flushes it before another GO. Read the result while running. Keep the ordinary lane 0 sequencer quiescent with mask zero.

For CAN, feed the unstuffed field from SOF through data in wire order. The hardware starts CRC-15 at zero with polynomial 0x4599. It appends the MSB-first remainder and inserts complementary symbols after five identical bits, including after a final run in the CRC. The following recessive level supplies the delimiter. A transceiver, arbitration and an acknowledging peer are external.

For USB, 11 bits select token CRC-5, other lengths select data CRC-16. The reflected feedback constants are 0x14 and 0xa001. The serializer appends the complemented LSB-first remainder and inserts a zero after six ones, then uses NRZI with the initial line high. The fixture exercises the protected field in isolation. SYNC, PID, EOP and differential transceiver signaling are outside this interface. The transmitter does not read precompiled CRCs or stuff bits from SRAM.

The loopback checker decodes the registered TX line independently one clock later, strips stuff symbols and rejects a missing transition in a stuff slot. Read CSR 51 after completion. The test uses a separate polynomial division oracle and recovers the sampled line from the external-pin transcript. The no-delay pad check compares each annotated output clock including host write cycles.

Run `python -m sim.test_live`, `python -m pytest -q sim` and the live and top SBY prove and cover tasks. A successful functional test does not establish analog signaling compliance.
