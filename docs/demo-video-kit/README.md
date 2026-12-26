# Two-minute demonstration

> **Archived V3 material.** This page describes the earlier V3 chip, not the submitted V2 chip. For V2 read the [README](../../README.md).

[Watch or download the MP4](demo_120s.mp4) · [Verification](../history/VERIFICATION_V3.md) · [Source captures](../judge/) · [Independent fixture contract](../INDEPENDENT_CHALLENGE_SPEC.md)

The standalone H.264 video includes English narration synthesized with Microsoft Zira. No live hardware is filmed. All examples use digital simulations or the routed layout. The displayed graph highlights candidate transitions in sequence. The probe panel replays the final ten symbols of the captured fault input against the learned rules.

| Time | Screen and evidence |
|---|---|
| 00:00–00:10 | Probe and reply, one symbol per 16 clocks |
| 00:10–00:35 | Four [learned hypotheses](../judge/switch.json) and three counterexamples |
| 00:35–00:55 | [Directed test counts](../judge/balanced.json) and synchronous symbol-level equivalence from reset |
| 00:55–01:15 | [Raw recorder](../judge/trace.csv), bit 13 of 01042083, separate witness 02836f80 |
| 01:15–01:35 | [Concurrent capture](../judge/duplex.vcd) and [continuous SPI](../judge/continuous.vcd) without chip select |
| 01:35–01:50 | [GDS render](layout.jpg) from [the default-branch run](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50707033032), four SRAMs |
| 01:50–02:00 | [Signal Lab](https://elgoghel.github.io/tt-protocol-emulator/Signal-Lab.html), eight-state example |

## Rebuild from the repository root

Use Windows, PowerShell 7, Microsoft Zira Desktop, Segoe UI, Consolas and Python 3.12. The packaged [lab capture](lab.png) and resized chip image let you render offline once the Python packages are installed.

```powershell
python -m pip install Pillow imageio-ffmpeg
./docs/demo-video-kit/narrate.ps1
python docs/demo-video-kit/movie.py
```

The scripts overwrite only the movie and intermediate render files in build/movie. The output is 1,440 frames at 12 fps. The frame preview is build/movie/sheet.png. Voice and encoder versions can affect the encoded bytes.

## Reproduce the source data

Follow [the setup and evidence commands](../history/VERIFICATION_V3.md). Start from a clean checkout and run the following after building the functional routed model. Capture switches intentionally replace their matching reference files. Review `git diff` before keeping changes.

```sh
python -m verification.switch_demo
python -m verification.reactive
python -m verification.switch_equivalence
python -m verification.switch_holdout --routed
python -m verification.continuous_spi --routed
```

The first two commands write build/judge. Compare against docs/judge. The final two compare new captures directly. To regenerate the physical image, download artifact gds_render from run 50707033032. Use Pillow to thumbnail gds_render.png to fit 2048 × 1000 with aspect ratio preserved and save RGB JPEG at quality 93. To recapture Signal Lab, open docs/arena/index.html in Edge at 1400 × 800, choose 8 states, run discovery, wait for Complete and save the visible viewport after scrolling the graph into view.

For a live presentation use the MP4 full-screen at 16:9 with audio. Pause at 01:05 to walk through the witness. For the older interactive plate sequence use `python -m verification.record_demo` with Playwright and Edge installed. The latter illustrates the original 2,000-word workload. Its [floorplan](floorplan.svg) shows placement origins from DEF, with routing omitted.
