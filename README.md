# Token-Budget Autopilot

**GBS Playbook 01 // Sven** · drop-in Grok Bot skill + `tg-budget` wrapper around [token-gatekeeper](https://github.com/BenFrohman/token-gatekeeper).

Route shell output, web fetches, file reads and logs through token-gatekeeper **before** they enter the model's context. Token sinks (binaries, base64/PEM blobs, minified bundles, lockfiles, DOM dumps, noisy build logs) become short stubs with disk pointers; healthy prose and code pass through byte-for-byte.

## What's inside

| Path | Purpose |
|---|---|
| [`skill/SKILL.md`](skill/SKILL.md) | Drop-in Grok Bot skill: when to gate, budget thresholds, passthrough guarantee, disk-pointer recovery |
| [`scripts/tg-budget`](scripts/tg-budget) | Zero-dependency Python wrapper: finds the native binary or the WASM/Node build, keeps a JSON savings ledger, enforces a per-command token ceiling (`scripts/tg-wrap` is a symlink to it) |
| [`tests/test_autopilot.py`](tests/test_autopilot.py) | 28 automated tests across the native and WASM engines |
| [`tests/fixtures/`](tests/fixtures) | The 15 token-gatekeeper benchmark fixtures (13 sinks + 2 healthy controls) |
| [`cards/`](cards) | 5-card visual playbook (1600×1050), rendered by `cards/render_cards.py` |
| [`data/`](data) | `token-gatekeeper-results.json` (verbatim benchmark results) and `local-verification.json` (this wrapper's run) |

## Quickstart

```bash
git clone https://github.com/BenFrohman/token-gatekeeper
git clone https://github.com/BenFrohman/token-budget-autopilot
cd token-budget-autopilot

scripts/tg-budget --which                       # shows native or wasm engine
python3 -m unittest discover -s tests -v        # 28 tests

scripts/tg-budget --stats -- cargo build        # gate a command (stdout + stderr)
curl -sL https://example.com | scripts/tg-budget -f page.html
scripts/tg-budget -f build.log path/to/build.log
scripts/tg-budget --ledger                      # cumulative tokens saved
```

Drop the skill in: copy `skill/SKILL.md` to your Grok Bot skills directory as `token-budget-autopilot/SKILL.md`.

### `tg-budget` options

```
tg-budget [options] [FILE]          gate a file or stdin
tg-budget [options] -- CMD ARGS     run CMD, gate its combined output, return CMD's exit code

-f, --filename NAME    filename hint for ignore rules / format detection
-c, --ceiling N        per-command token ceiling (default 8000, env TG_BUDGET_CEILING; 0 disables)
    --strict           exit 10 if the ceiling truncated output
    --engine auto|native|wasm
    --gatekeeper PATH  explicit binary or gatekeeper.mjs
    --state-dir DIR    ledger/blobs/spills directory (default ./.tg-budget)
    --stats | --report one-line summary | JSON report on stderr
    --ledger | --ledger-json | --reset-ledger
    --which            show detected engine and token counter
    --no-ignore | --no-compact   passed through to token-gatekeeper
```

When gated output still exceeds the ceiling, `tg-budget` keeps the head (~60%) and tail (~40%), inserts a pointer line, and writes the full gated output to `.tg-budget/spills/<hash>.txt`.

Token counts use tiktoken `o200k_base` when importable (the benchmark tokenizer); otherwise a deterministic estimate labelled `"estimate"`.

## Verified numbers

From token-gatekeeper `benchmarks/results.json` (tiktoken 0.14.0 / o200k_base, default settings):

| Category | Tokens before → after | Cut |
|---|---|---|
| 1 Byte-fallback Unicode | 31,316 → 197 | 99.37% |
| 2 Compressed / binary | 33,511 → 203 | 99.39% |
| 3 Binary-in-text (base64, PEM, notebooks) | 34,944 → 328 | 99.06% |
| 4 Web / compiler bloat (DOM, min.js, maps, SVG) | 129,954 → 4,350 | 96.65% |
| 5 Structured data (lockfile, CSV, OpenAPI) | 355,029 → 1,412 | 99.60% |
| 6 Terminal / build logs | 14,472 → 1,347 | 90.69% |
| **All 13 sinks** | **599,226 → 7,837** | **98.7%** |
| Healthy controls (`control_README.md`, `control_lib.rs`) | 5,543 → 5,543 | 0.0% (byte-identical) |

Latency: median 0.73–20.47 ms per call including process startup.

This wrapper, run locally on the same fixtures with `--ceiling 0` and tiktoken o200k_base (`data/local-verification.json`):

| Engine | Sink tokens before → after | Reduction | Controls |
|---|---|---|---|
| native | 599,226 → 7,722 | 98.71% | byte-identical |
| wasm/node | 599,226 → 7,666 | 98.72% | byte-identical |

Outputs are a little smaller than the upstream 7,837 because `tg-budget` writes blobs under `.tg-budget/blobs/` and the WASM engine uses short `blob://` ids, so pointer paths differ in length.

Test suite: **28/28 passing** with system Python 3.13 (estimate counter) and with Python + tiktoken 0.14.0, covering both engines.

## Visual playbook

| Card | File |
|---|---|
| Cover | [`cards/card_01_cover.png`](cards/card_01_cover.png) |
| 01 / Where tokens actually die | [`cards/card_02_problem.png`](cards/card_02_problem.png) |
| 02 / The 4-stage pre-context gate | [`cards/card_03_pipeline.png`](cards/card_03_pipeline.png) |
| 03 / Drop-in Grok Bot autopilot rules | [`cards/card_04_autopilot.png`](cards/card_04_autopilot.png) |
| 04 / Run it in 30 seconds | [`cards/card_05_install.png`](cards/card_05_install.png) |

Re-render: `python3 cards/render_cards.py "28/28 passing"` (needs Pillow; portrait path via `SVEN_PORTRAIT`).

## Reproduce the build from your terminal

```bash
git clone https://github.com/BenFrohman/token-gatekeeper ../token-gatekeeper
(cd ../token-gatekeeper && cargo build --release)   # optional; otherwise the committed WASM build + Node >= 18 is used
python3 -m unittest discover -s tests -v
```

## License

MIT © 2026 Benjamin Frohman. See [LICENSE](LICENSE).
