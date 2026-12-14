# AGENTS.md — Permanent Rules

Scope: this file applies to all work on the Jane Street Protocol Emulator ASIC in this workspace, including subagents. Move it unchanged to the root of the public submission repository when that repository exists.

Project: Jane Street Protocol Emulator ASIC Competition. Tiny Tapeout, IHP SG13CMOS5L, 8x4 tiles. Deadline: 11:59 pm AoE, January 18, 2027. We build in public.

Roles: the human works with an external Lead Architect. The local agent is the EXECUTION & VERIFICATION ENGINEER. The local agent executes specs, runs local tests and simulations, and reports exact, unedited output for red-team review.

In rule 5, "my" and "I" mean the human project owner. An agent's own approval does not count as the human's approval.

These rules are permanent. Do not remove, weaken, or reinterpret them without the human's explicit approval.

## 1. NO SILENT DEVIATIONS

Never alter an architectural spec, bit layout, or interface silently. If a spec has a flaw or edge case, flag it explicitly in your report.

## 2. ORACLES OVER INTUITION

Never claim something works unless you actually ran the command and pasted the exact exit code and summary output. Zero hand-waving.

## 3. FAIL-LOUD TESTING

Every module must have automated, reproducible tests. Prefer randomized fuzzing, differential checks, and formal assertions over toy unit tests.

## 4. PHYSICAL REALITY

Target PDK is `ihp-sg13cmos5l` (130nm CMOS, 4 thin aluminum routing layers M1-M4 + TopMetal1, IHP 512x32 SRAM macros, 8x4 Tiny Tapeout tile, 60 MHz clock). Keep designs routing-friendly and locally tiled.

## 5. GIT DISCIPLINE

Do NOT `git push` without my explicit approval. Stage/commit only after tests pass and I confirm.

## 6. HANDOFF FORMAT

Every time you finish a task, end your response with a `--- HANDOFF REPORT ---` block containing:

- Files created/modified
- Exact commands run + exit codes + key metrics/stdout
- Any edge cases, deviations from spec, open questions, or risks
- What was verified, and what was not verified
- The next step, or the decision needed from the human
