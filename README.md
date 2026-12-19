![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# Programmable protocol emulator

Four programmable lanes share a 60 MHz clock. Each has a 512×32 SRAM for transitions, waveforms or a trace. A host-side Mealy learner uses the first observed disagreement to refine its next program. The routed design includes a 64-tap output chain, matched replica and live FIFO serializer for protected CAN and USB fields.

[The frozen build](https://github.com/Elgoghel/tt-protocol-emulator/actions/runs/50489435167) passed timing, 10/10 Precheck and hosted gate-level simulation. All numbers describe simulation or extracted layout. No fabricated silicon has been measured.

- [Final audit, reproduction instructions and limitations](docs/FINAL_MARATHON_REPORT.md)
- [Technical paper](docs/TECHNICAL_PAPER.md) and [post-route equivalence](docs/POST_PNR_LEC.md)
- [42 routed exercises and waveform downloads](docs/SIGROK_VERIFICATION.md)
- [Live FIFO control](docs/LIVE_FIELDS.md) and [extended host commands](docs/SLICE6_HOST.md)

Open [Signal Lab](docs/arena/index.html) locally in a browser for the self-contained demo. The interactive learner runs in JavaScript. The evidence tab displays archived gate-model results. Rebuild this version with `python -m verification.frozen_arena`.

```sh
python verify_submission.py --quick
```

## Earlier experiments

- [Slice 4 learning experiment and formal checks](docs/SLICE4.md)
- [Host bus and pin assignments](docs/info.md)
- [Numerical budget for the proposed 32×8 timing front end](docs/PHYSICS_BUDGET.md)

## Tiny Tapeout template references

- [Read the documentation for project](docs/info.md)

## What is Tiny Tapeout?

Tiny Tapeout is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

To learn more and get started, visit https://tinytapeout.com.

## Set up your Verilog project

1. Add your Verilog files to the `src` folder.
2. Edit the [info.yaml](info.yaml) and update information about your project, paying special attention to the `source_files` and `top_module` properties. If you are upgrading an existing Tiny Tapeout project, check out our [online info.yaml migration tool](https://tinytapeout.github.io/tt-yaml-upgrade-tool/).
3. Edit [docs/info.md](docs/info.md) and add a description of your project.
4. Adapt the testbench to your design. See [test/README.md](test/README.md) for more information.

The GitHub action will automatically build the ASIC files using [LibreLane](https://www.zerotoasiccourse.com/terminology/librelane/).

## Enable GitHub actions to build the results page

- [Enabling GitHub Pages](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part)

## Resources

- [FAQ](https://tinytapeout.com/faq/)
- [Digital design lessons](https://tinytapeout.com/digital_design/)
- [Learn how semiconductors work](https://tinytapeout.com/siliwiz/)
- [Join the community](https://tinytapeout.com/discord)
- [Build your design locally](https://www.tinytapeout.com/guides/local-hardening/)

## What next?

- [Submit your design to the next shuttle](https://app.tinytapeout.com/).
- Edit [this README](README.md) and explain your design, how it works, and how to test it.
- Share your project on your social network of choice:
  - LinkedIn [#tinytapeout](https://www.linkedin.com/search/results/content/?keywords=%23tinytapeout) [@TinyTapeout](https://www.linkedin.com/company/100708654/)
  - Mastodon [#tinytapeout](https://chaos.social/tags/tinytapeout) [@matthewvenn](https://chaos.social/@matthewvenn)
  - X (formerly Twitter) [#tinytapeout](https://twitter.com/hashtag/tinytapeout) [@tinytapeout](https://twitter.com/tinytapeout)
  - Bluesky [@tinytapeout.com](https://bsky.app/profile/tinytapeout.com)
