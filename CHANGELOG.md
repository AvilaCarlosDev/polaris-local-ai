# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- **License: MITNC-1.0** (MIT + No Claude, by
  [the-shop/mitnc](https://github.com/the-shop/mitnc)). The repository is
  source-available, not OSI open source: MIT-style terms for everyone except
  Anthropic, PBC. `LICENSE`, `NOTICE` and both READMEs were updated (badge
  `License-MITNC--1.0-red`); model weights and third-party components keep
  their own licenses. Published releases keep the license they shipped with.
- **Hero scene redrawn as STRAW HAT VOYAGE** (`scripts/hero-scene.py`, 870
  frames at 1600×900, 29 s): a voxel pirate ship with a lion figurehead and a
  straw-hat emblem on the main sail, sailing beside an island with a larger
  three-roof Asian-style castle and cherry blossom. Island radius 6.8 → 8.5,
  sea radius 31, ship moved so both stay apart and the spire clears the title
  bar. `docs/media/hero-scene-preview.webp` is now the full 29 s loop (290
  frames, 10 fps, 4.0 MB); the README captions name the stack model
  (`qwen4-35b-a3b` on the Strata gfx803 port) and state that the scene is
  procedural Pillow with no model.
- **The 35B engine is Strata** (v0.2.30, engine 0.1.79) through the community
  gfx803 port, with the production finetune (Swift-Qwen4-35B-A3B GSQ-RCO
  IQ3_S) packed for it. Same `qwen4-35b-a3b` name on the router, so no client
  changed. Measured on this machine: prefill 7,938 tokens **104.9 → 177 t/s**,
  decode **17.9 → 26.9 t/s**, and a 16 K-token agent turn now starts in
  **0.84 s** instead of re-prefilling (15,953 of 15,992 tokens reused).
  Context 65,536 → 98,304; vision moved to the elastic CPU tower that ships
  with the port. llama.cpp keeps the 9B, the 4B Portero and the embeddings.
  Full recipe, config, traps and rollback: [docs/STRATA.md](docs/STRATA.md).
- **Clients now declare the real 96K window.** The gateway catalog reports
  `qwen4-35b-a3b` at `98304` (descriptions corrected: Strata, single slot), and
  Hermes sets `context_length: 98304` in the model, the provider and the model
  map, plus `compression.threshold_tokens: 60000` (was 45,000) and
  `protect_last_n: 8`. Over-declaring the window made Hermes skip the
  compressions it needed; see [docs/HERMES.md](docs/HERMES.md).

### Added

- **Measured 96K behaviour and the agent path** (2026-12-16): the gateway now
  advertises `qwen4-35b-a3b` at 98,304 with real descriptions, Hermes runs
  `context_length: 98304` and `compression.threshold_tokens: 60000`. Cold
  prefill is linear at ~190 t/s (61,860 tokens = 322 s), warm reuse is 0.4–1.0 s,
  and the same 12-task battery scores 12/12 direct (median 10.2 s) and 12/12
  through Hermes (median 58.6 s). A real Hermes compression at 61,063 tokens
  took 241 s, reclaimed 28,776 tokens and left the next request at 21,775.
  Tables: [docs/BENCHMARKS.md](docs/BENCHMARKS.md#96k-on-strata-and-the-same-work-through-hermes--2026-12-16);
  raw logs in `docs/evidence/2026-12-16-*`.
- `systemd/ia-strata.service`: the engine as a unit, next to the llama.cpp
  ones. The container needs `/dev/kfd` plus the render nodes; without it the
  runtime fails with no useful message.
- `scripts/strata/prep-pack.sh` and `scripts/strata/cfg.example.json`: the
  four packing steps and the gfx803 run config that survives 6+ hour agent
  loops (96K, `--vram-reserve-mib 576`, `--resident-experts`,
  `conversation-cache-mib 2048`, `reasoning_budget_tokens 2048`).
- `docs/STRATA.md`: what changed and why, the measured comparison, the
  eight traps that cost real time (the gateway `Wants=` resurrecting the
  llama.cpp backends into swap, `reasoning_budget_tokens: 0` meaning *no cap*,
  `--kv-resident` at 4.29 t/s on Polaris, and others) and the 30-second
  rollback.

- `ornith-1.5-35b-a3b-ad-iq4_xs` (AtomicChat `AD-IQ4_XS-IQ3_S`, 16.4 GiB):
  `--n-cpu-moe 30` with `-c 65536` (7.4 GB VRAM; 28 reaches 8.2 GB with no
  gain). Under evaluation; no MTP layers in this GGUF.

- `qwen3.6-35b-a3b-ud-iq4_xs-ngram` router id: Qwen3.6 with `--spec-type
  ngram-mod` (edits 17.0 → 27.4 tok/s). `scripts/bench-spec/` with the
  speculative-decoding and Bonsai 27B 1-bit measurements (Bonsai not adopted:
  prefill ~4× slower than Qwen3.6 on the RX 580).
- `scripts/bench-images-tasks.py`: SD 1.5 vs SD 3.5 on five everyday tasks.

- `scripts/bench-agents/`: agent task matrix (OpenCode and Hermes) with five
  tasks and hidden graders, runner `rondas.sh`. Results of the 4-round run in
  `docs/BENCHMARKS.md` → *Agent task matrix (4 rounds) — 2026-10-25*.
- `ornith-1.5-9b-nothink` alias in `router.py` (Ornith 9B with
  `--reasoning-budget 0`).

- **Qwen3.6-35B-A3B** (`qwen3.6-35b-a3b-ud-iq4_xs`, unsloth `UD-IQ4_XS`) in
  `router.py`: `-ngl 99 --n-cpu-moe 30 -ub 2048 --reasoning-budget 0`. Fastest
  model measured for agent use (244 s on the real OpenCode task, 23/23 tests).
  See `docs/BENCHMARKS.md` → *MoE offload tuning … 2026-10-25*.

- `docs/RELEASE-COMPARISON.md` gained the **post-maintenance comparison
  (2026-10-23)** with raw rows in `docs/evidence/2026-10-23-postmant-text.jsonl`:
  all six models re-measured with `scripts/bench-release.py` after the venator
  and r2d2 OS updates (kernel `7.0.14-25-pve`) and a full reboot. No decode or
  wall-time regression; the October 6–8 historical numbers reproduce within ~1 %.

- `docs/LOCAL-STABILITY.md` gained **Slot contention — 2026-10-23**: the
  diagnosis of the reported slowness (one ~52 K-token client re-prefilling
  403 s per turn on the single slot), the before/after checks, the measured
  Hermes cold/warm turns (138.65 s / 16.86 s) and the client-occupancy rules.

- `docs/HERMES.md` gained **Keep a stalled request from hanging**:
  `request_timeout_seconds` / `stale_timeout_seconds` on the local provider and
  keeping `fallback_providers: []`, with the reasoning for each value.

### Removed

- Router entries for Qwen2.5 7B, Qwen2.5 Coder 7B and Qwen3-30B-A3B (files
  deleted from the server on 2026-10-26). The `general` and `code` aliases
  now point at Ornith 9B and Qwen3.6, so old clients keep working.

### Changed

- OpenCode's default local model is now `ornith-1.5-35b-a3b-ad-iq4_xs`
  (39/40 in OpenCode and Hermes, see *Ornith 1.5 35B-A3B in the agent matrix*).

- `router.py`: Qwen3-30B-A3B now keeps attention on the GPU and only 40 of 48
  layers' experts on the CPU (`-ngl 99 --n-cpu-moe 40 -ub 2048`). Prefill on
  long prompts 94 → 152 tok/s, decode 10 → 17 tok/s, VRAM 7.6 GB at `-c 65536`.

## [0.4.0] - 2026-10-22

### Changed

- Text models use automatic layer fitting with a 64K context and one slot.
  Image backends are stopped before text inference and after image generation;
  the installer leaves image services disabled at boot for on-demand loading.

### Added

- `scripts/bench-release.py` and `docs/RELEASE-COMPARISON.md`: same-day cold/warm
  router A/B, sampled memory and long-context image→text checks with raw evidence.

- **`docs/PORTABLE.md`** — the second machine, **Ossus** (Ryzen 5 PRO 4650U,
  22 GB, no discrete GPU), where a text-only llama.cpp runs in **normal RAM**
  (`n-gpu-layers = 0`, systemd user unit on port 8091). Measured against the
  Vega iGPU with `scripts/bench-portable.py`: CPU 12.3 / 6.6 tok/s vs iGPU
  14.8 / 8.1 tok/s on the 1.5 B and 3 B models — the iGPU's ~20% does not beat
  sharing the desktop's RAM, so the preset stays CPU. Raw rows in
  `docs/evidence/2026-10-08-ossus-portable.jsonl`. `docs/HARDWARE.md` now
  names the machine it describes (Venator) and links there.

- **`scripts/bench-slots.py`** — reproducible A/B of the KV slot cache: same
  model, same 19,648-token prompt, same restart, with and without the saved
  slot file. Re-measured on 2026-10-08 (n=3): a swap goes from **165.8 s to
  5.8 s** and image → chat from **167.8 s to 7.8 s**. Section and raw rows in
  `docs/BENCHMARKS.md` and `docs/evidence/`.
- **`scripts/bench-images.py`** — stable-diffusion.cpp vs ComfyUI with the
  same prompt, seed, size, steps and sampler. On the RX 580, sd.cpp + Vulkan
  is ~5× faster than ComfyUI, which can only use the CPU on Polaris (SD 1.5:
  26.3 vs 126.5 s; SD 3.5 Medium: 55.0 vs 277.1 s). On the CPU alone ComfyUI
  is the faster engine — documented too.
- `scripts/repro-agent-stall.py` reproduces the three router behaviours
  behind the agent stall on the CT; `tests/test_forward.py` covers them in CI
  with a fake upstream.
- `scripts/bench-summary.py` times an agent's compression summary with the
  reasoning unbounded, bounded (`reasoning_budget_tokens`) or off. With
  ornith, a 1024-token budget keeps the summary as detailed as unbounded and
  cuts it from 328–856 s to 197–266 s; thinking off is faster but uneven.
- `repro-agent-stall.py --only agent`: the eviction check shaped like a real
  agent turn (reply without its reasoning plus a new question). 104 tokens
  re-read after a side request on a 34K-token conversation.

### Fixed

- Healthy same-model requests now run deferred slot restoration before forwarding,
  preserving the conversation cache after image generation even when the caller
  waits for the restarted server to become healthy.
- Load failures return a complete JSON 503 with the correct Content-Length,
  preventing clients from waiting for bytes that will never arrive.

- **Agent context compression no longer stalls for 300 s.** Diagnosed from
  the llama-server log of a real Hermes session (five 300 s stalls in one
  evening) and fixed in the router:
  - `forward_live()` streams responses as they arrive and cancels the
    upstream request when the client hangs up. Before, an abandoned request
    kept llama-server generating — and the router lock held — for **124 s**
    (plain) / **104 s** (SSE) after the client left; now **0.5 s**.
  - Requests without any output cap get `max_tokens: 16384`
    (`IA_DEFAULT_MAX_TOKENS`, 0 disables). Ornith had written 9,898 tokens
    into a summary Hermes sent uncapped. A first cut used 4096: in the
    end-to-end Hermes run the summary came back in 4 min 20 s but ornith had
    spent the whole cap reasoning, the reply ended in `finish_reason=length`
    and Hermes discarded it. Hermes asks for summaries of up to 10K tokens,
    so the floor is 16384; abandoned requests are cut by `forward_live()`.
  - Every model runs with `--parallel 1`. Four slots split the 64K KV cells,
    and a side request evicted the conversation: **55,260 tokens re-read in
    448 s**; with one slot, **4 tokens in 0.2 s**.
- `docs/HERMES.md`: `compression.threshold` is raised to 75% by Hermes for
  small windows; use `threshold_tokens` (36000 here), and keep it above the
  post-compaction size or it fires every turn.
- `docs/HERMES.md`: the summary's reasoning is bounded with
  `auxiliary.compression.extra_body.reasoning_budget_tokens: 1024`, and
  Engram is documented as a local MCP server (it no longer runs on the CT).

## [0.3.0] - 2026-10-06

### Added

- **KV slot cache across restarts** (`router.py`): `llama-server` now runs
  with `--slot-save-path /var/lib/llama-slots/`. The router dumps every slot
  to disk before stopping the server (model swap, or freeing VRAM for SD) and
  restores them when the same model loads again. Measured on real hardware
  with a 19,845-token prompt on the `qwen2.5-7b`: a swap used to cost
  **166.8 s** of prefill and now answers in **4.5 s**
  (`cached_tokens: 19,844`); the full image → chat path went from **167.9 s
  to 9.5 s**. A save writes the whole 577 MB file in 0.2–1.3 s and a restore
  takes 0.2 s. Cold requests are unchanged — there is nothing to restore —
  and the process restart itself (~6–10 s) still happens: what disappears is
  the huge prefill.

### Fixed

- **Saves can no longer clobber the cache.** llama-server writes a header
  file even when the slot holds no KV (`n_saved: 0`, 36 bytes), so a save
  against a freshly started server would destroy the good 577 MB file. Saves
  now go to a temp file and are promoted with `os.replace()` only when
  `n_saved > 0`, and restores skip stubs smaller than 4 KB.
- **The router's state file survives restarts.** `STATE` moved from
  `/run/llama-router/model` to `/var/lib/llama-router/model` and
  `router.service` dropped `RuntimeDirectory=`. After a deploy or a router
  crash, `current()` returned `""`: the router forced one unnecessary reload
  and — with the new cache — silently skipped the save, losing the warm KV
  without a log line. `SETUP`, `TROUBLESHOOTING` and `EXPECTATIONS` now
  document the persistent path.

## [0.2.0] - 2026-10-05

### Added

- **Category selector**: every id in `GET /v1/models` now carries a `category`
  (`texto`, `vision`, `multitarea`, `imagen`, `audio`) and the list is sorted by
  it, so a client can group the models instead of guessing from the ids.
  `models_payload()` is separated from the HTTP handler so the contract is
  testable in CI without systemd or a running server.
- **`clients/ia-models`**: CLI that prints the router's models grouped by
  category (`-c <category>`), marks the one currently loaded, and falls back to
  the same `IA_API` / `IA_SECRETS` / `IA_KEY` conventions as `ia-imagen`.
- **Whisper, packaged**: `systemd/whisper-server.service`, a CPU-only
  `build_whisper()` in `setup.sh` and docs in `SETUP.md` / `MODELS.md`. The
  audio category is advertised only when the weight exists — without
  `ggml-medium.bin` the installer skips both the build and the unit, instead
  of shipping a crash loop.
- **Harmony tests** (`tests/test_units.py`): the units and the installer may
  not drift apart. They check that every unit can be enabled, that its
  dependencies are services this repo ships, that every `/opt` path it uses is
  a directory `setup.sh` provisions, that the Python entrypoints are deployed,
  and that `setup.sh --check` parses and reports every unit — all without root,
  systemd or a GPU. CI also shellchecks `clients/ia-imagen` now.
- **README hero video**: `scripts/hero-demo.sh` drives a real run — models by
  category, a chat completion, an SD 3.5 image — recorded with asciinema.
  The release carries the MP4; `docs/media/hero-preview.webp` is the clickable
  preview (26 KB).
- **Local evidence log** (`docs/evidence/`): every hero artifact must be
  produced on our own hardware. The baseline records the GPU (Radeon RX 580
  8 GB), the ports of each service, live measurements of the router, llama and
  whisper, and the first title candidates generated by the local `qwen2.5-7b`
  — prompt, tokens and timing included.
- **Voxel hero video**: `scripts/hero-scene.py` + `scripts/hero-scene.sh` render
  and encode the 29 s **FLOATING ISLAND MIRAGE** diorama (870 frames, 1600x900
  → 1280x720) entirely on the CT: Pillow renders, ffmpeg encodes, no network.
  Title generated by the local `qwen2.5-7b`; preview in
  `docs/media/hero-scene-preview.webp`. CI shellchecks the new script.

### Fixed

- `sd-server-sd15.service` had no `[Install]` section, so
  `systemctl enable --now sd-server-sd15` failed silently: the unit ran until
  the next reboot and then stayed off.
- `setup.sh` never copied `router.py` / `image-mcp.py` into `/opt/ia`, so a
  clean install produced units pointing at files that did not exist. There is
  an explicit `Application` step for them now.
- The 0.1.0 changelog claimed units (image bridge, Tailscale exposure) that
  were never part of this repository.

### Changed

- `engram-proxy.service` moved to `systemd/optional/`: it hardcodes a LAN IP
  and requires `engram.service`, neither of which belongs to a portable
  install, so `setup.sh` no longer installs it.

## [0.1.0] - 2026-10-04

First public release: a complete local AI stack on an AMD Radeon RX 580 2048SP (8 GB VRAM) with 32 GB of RAM.

### Added

- **OpenAI-compatible router** (`router.py`): one endpoint for six text/vision model ids plus image generation, with aliases (`fast`, `general`, `ornith`, `imagen`, …), Bearer auth via `IA_API_KEY`, SSE streaming and on-demand model swapping. The swap is serialised under a process lock so concurrent clients queue instead of restarting `llama-server` on top of each other.
- **Image generation**: SD 3.5 Medium and SD 1.5 behind the same endpoint, with `image-mcp.py` as an MCP bridge for agents and `clients/ia-imagen` as a CLI that saves the result locally.
- **Install script** (`setup.sh`): checks GPU, Vulkan driver, RAM and disk before touching anything, builds what is missing and installs the systemd units. It refuses to run on hardware that cannot run the stack.
- **Systemd units** (`systemd/`): `llama-server`, `router`, `sd-server`, `sd-server-sd15` and `engram-proxy`, each with its own health and ordering rules.
- **Measured docs** (`docs/`): BENCHMARKS (cold vs warm, agent latency, all measured on real hardware), EXPECTATIONS, HARDWARE, MODELS, SETUP, TROUBLESHOOTING and HERMES (using the stack as an agent engine).
- **CI**: `ruff` for Python lint, `pytest` for router contract tests (model table, aliases, image ids, unit wiring) and `shellcheck` for `setup.sh`, running on pushes and pull requests.
- **README hero capture**: a real transcript — one `curl` chat completion and one `ia-imagen` generation — composited with the generated image.
