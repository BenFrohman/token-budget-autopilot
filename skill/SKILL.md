---
name: token-budget-autopilot
description: Keep every Grok Bot turn inside its token budget by routing shell output, web fetches, file reads and logs through token-gatekeeper (via scripts/tg-budget) before anything enters context. Healthy prose and code pass through byte-for-byte; token sinks become short stubs with disk pointers you can recover on demand.
---

# Token-Budget & Usage Autopilot (GBK Playbook 01 // Kira)

Use this skill whenever a command, fetch, file read or log could return more than a screenful of output, and always before reading generated artifacts (bundles, lockfiles, source maps, notebooks, CSVs, binaries).

## Setup (once per workspace)

```bash
# 1. the gate (native binary in pkg/, or the WASM build + Node >= 18)
git clone https://github.com/BenFrohman/token-gatekeeper ../token-gatekeeper
#    optional build: (cd ../token-gatekeeper && cargo build --release)

# 2. confirm tg-budget finds an engine
scripts/tg-budget --which
#    {"engine": "native", ...}  or  {"engine": "wasm", ...}
```

Engine discovery order: `--gatekeeper PATH`, `$TOKEN_GATEKEEPER_BIN`, `token-gatekeeper` on `PATH`, a sibling `../token-gatekeeper` checkout (`pkg/` or `target/release/`), then `node` + `pkg/gatekeeper.mjs` + `pkg/token_gatekeeper.wasm`. Force one with `--engine native|wasm`.

## Rules

### 1. Shell pipes
Run commands that may be noisy through `tg-budget`. It captures stdout **and** stderr, gates them, and returns the command's own exit code.

```bash
scripts/tg-budget --stats -- cargo build          # known log producers get the log compactor
scripts/tg-budget --stats -- pytest -q
scripts/tg-budget -f build.log -- make -j8        # -f forces the filename hint
```

For a pipeline you already have, pipe it in with a filename hint:

```bash
some_command 2>&1 | scripts/tg-budget -f build.log
```

### 2. Web fetch
Never put raw HTML, minified bundles or source maps into context.

```bash
curl -sL "$URL" | scripts/tg-budget -f page.html
scripts/tg-budget vendor.bundle.min.js
scripts/tg-budget package-lock.json
```

### 3. Log triage
```bash
scripts/tg-budget -f build.log logs/build.log
scripts/tg-budget --ceiling 4000 -f ci.log ci.log
```

### 4. File reads
Before reading a file you did not write yourself, or any file over ~20 KB, gate it first:

```bash
scripts/tg-budget path/to/file
```

## Budget thresholds

| Situation | Action |
|---|---|
| Output is healthy prose/code and small | Passthrough, byte-identical. Read normally. |
| Any command/fetch/log that could exceed ~2,000 tokens | Route through `tg-budget`. |
| Gated output still above the ceiling | Default ceiling is **8,000 tokens** per command. `tg-budget` keeps the head (~60%) and tail (~40%), inserts a pointer line, and saves the full gated output under `.tg-budget/spills/`. |
| Need a hard stop | Add `--strict`: exit code 10 when the ceiling truncated output. |
| Change the ceiling | `--ceiling N` or `TG_BUDGET_CEILING=N`; `--ceiling 0` disables it. |

## Guarantees

- Healthy prose and source code pass through **byte-for-byte unchanged** (verified by `cmp` on the token-gatekeeper controls `control_README.md` and `control_lib.rs`, and by this repo's tests).
- Nothing is deleted. Content removed from context is either a summary of it, or saved to disk and referenced by a pointer:
  - native engine: `.tg-budget/blobs/<hash>.<ext>` (externalized blobs, stage-3 raw payloads, full JSON/CSV)
  - WASM engine: content-addressed `blob://<hash>.<ext>` ids (the WASM build does not write blobs to disk)
  - ceiling spills: `.tg-budget/spills/<hash>.txt`

## Disk-pointer recovery workflow

1. Read the stub. It names what was withheld and where it is, e.g.
   `raw payload saved -> .tg-budget/blobs/626c95e3539aac77.txt` or
   `[externalized: pem certificate, 1.2 KB -> .tg-budget/blobs/667ab09dcb5d6aa5.pem]`.
2. Query the saved file narrowly instead of reading it whole:
   ```bash
   rg -n "error|FAILED" .tg-budget/blobs/<hash>.txt | scripts/tg-budget -f rg.txt
   jq '.paths | keys' .tg-budget/blobs/<hash>.json | head -50
   sed -n '120,180p' .tg-budget/spills/<hash>.txt
   ```
3. If the stub says a file was ignored (`*.min.js`, `*.map`, lockfiles) and you truly need its content, rerun with `--no-ignore`; content-based stages then summarise it.
4. Binary stubs (stage 1) carry type, size, SHA-256 and entropy. Use file-specific tools (`file`, `xxd | head`) rather than reading the bytes.

## Session ledger

Every run appends to `.tg-budget/ledger.json` (override with `--state-dir` or `$TG_BUDGET_LEDGER`):

```bash
scripts/tg-budget --ledger        # runs, tokens in/out/saved, bytes saved, ceiling hits
scripts/tg-budget --ledger-json   # full ledger
scripts/tg-budget --reset-ledger
```

Token counts use tiktoken `o200k_base` when it is importable, otherwise a deterministic estimate labelled `"estimate"`. Report ledger numbers with the counter that produced them.

## Do not

- Do not gate content the user explicitly asked to see verbatim (e.g. a diff under review); use `--ceiling 0` and read the gated output, which is unchanged for healthy text.
- Do not paste raw command output into context "just this once" when it is a known sink.
- Do not delete `.tg-budget/` mid-session; it holds the recoverable payloads.
