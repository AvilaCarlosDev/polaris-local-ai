# polaris-local-ai

[**English**](README.md) · [Español](README.es.md)

<p align="center">
<a href="https://github.com/AvilaCarlosDev/polaris-local-ai/actions/workflows/ci.yml"><img src="https://github.com/AvilaCarlosDev/polaris-local-ai/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/License-MITNC--1.0-red.svg" alt="License: MITNC-1.0"></a>
<a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases"><img src="https://img.shields.io/github/v/release/AvilaCarlosDev/polaris-local-ai" alt="Release"></a>
<a href="docs/HARDWARE.md"><img src="https://img.shields.io/badge/AMD-RX%20580%208%20GB-orange" alt="Runs on AMD RX 580 8 GB"></a>
</p>

**A full local AI stack — text, vision and image generation — on an AMD Radeon
RX 580 2048SP (8 GB VRAM) with 32 GB of RAM.** No cloud, no API bills. The
production catalog: `qwen4-35b-a3b` (35B MoE, 96K context, vision, native MTP)
on **Strata** through the community gfx803 port; `ornith-9b`, `ornith-9b-gpu`
and `qwen3.5-4b` on **llama.cpp** (the GPU 9B over Vulkan); `qwen3-embedding-0.6b`
for embeddings; and SD 3.5 Medium for images. It serves as the inference
engine for OpenCode, Hermes Agent and Pi.

**What you are watching:** a demo scene rendered and encoded on the reference machine — procedural voxels drawn with Pillow, no model. It shows the box doing real work end to end, not a model output by itself.

<p align="center"><img src="docs/media/hero-scene-preview.webp" width="720" alt="STRAW HAT VOYAGE: a voxel pirate ship with a lion figurehead and a straw-hat emblem on the main sail, a tiny crew on deck, sailing next to an island with a three-roof Asian-style castle and cherry blossom on the sea, orbited by the camera"><br>
<sub>STRAW HAT VOYAGE — 29 s loop (870 frames rendered at 1600×900 with <code>scripts/hero-scene.py</code>; procedural voxels with Pillow, no model; the model of the stack is <code>qwen4-35b-a3b</code> on the Strata gfx803 port). The <a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero-scene-720.mp4">v0.2.0 clip</a> is the earlier FLOATING ISLAND MIRAGE render</sub></p>

**Second clip:** what the production gateway serves today — `qwen4-35b-a3b` on the Strata gfx803 port, `ornith-9b`, `ornith-9b-gpu` and `qwen3.5-4b` on llama.cpp, `qwen3-embedding-0.6b`, and SD 3.5 Medium for images — with the December numbers measured on the RX 580. Everything runs on the machine; nothing leaves it.

<p align="center"><a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero.mp4"><img src="docs/media/hero-preview.webp" width="720" alt="The current gateway catalog on :8096: qwen4-35b-a3b on the Strata gfx803 port, ornith-9b, ornith-9b-gpu and qwen3.5-4b on llama.cpp, qwen3-embedding-0.6b, the December benchmark numbers and SD 3.5 Medium for images"></a><br>
<sub><a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero.mp4">v0.2.0 recording (29 s)</a> — the original router-era run; preview regenerated from the current gateway catalog and <a href="docs/BENCHMARKS.md">BENCHMARKS.md</a></sub></p>

> **Inspired by [Strata](https://github.com/Niko1221/Strata).**
> Strata proved that a serious local inference stack can be packaged so a normal
> person can run it on a normal PC. This repository follows that same idea —
> one install script, an OpenAI-compatible API on localhost, docs with real
> numbers — but for older hardware and with a different engine. No Strata code
> is included. Credits to its author for the concept and the bar it set.
> See [NOTICE](NOTICE) for the full attribution notice.

---

## Why this exists

Strata targets 12 GB+ cards from the RX 6800 series upward, and its AMD path
requires ROCm 7, which dropped the Polaris architecture years ago. An RX 580 —
still a very common card — is out of scope for it.

This stack does not care. For the 35B it uses the community **Strata gfx803
port** (its self-contained ROCm runtime needs no system ROCm); the rest runs
on **llama.cpp**, with **Vulkan through Mesa's RADV driver** for the GPU model
— both support Polaris. It leans on **32 GB of system RAM** for experts and
models that do not fit in 8 GB of VRAM. The live catalog is five models behind
one OpenAI-compatible gateway: `qwen4-35b-a3b` (35B MoE, 3B active, 96K,
vision, native MTP) on Strata; `ornith-9b`, `ornith-9b-gpu` and `qwen3.5-4b`
on llama.cpp; `qwen3-embedding-0.6b` on CPU — plus SD 3.5 Medium for images.

## What you get

| | |
|---|---|
| **Text** | `qwen4-35b-a3b` on Strata: 35B MoE (3B active), 98,304-token window, MTP, 20–25 tok/s; `ornith-9b` (CPU) and `ornith-9b-gpu` (GPU on demand) on llama.cpp; `qwen3.5-4b` gatekeeper on CPU |
| **Vision** | `qwen4-35b-a3b` with the Strata BF16 mmproj on the elastic CPU tower (invoice read in 12.8 s direct, 15.4 s through the gateway) |
| **Embeddings** | `qwen3-embedding-0.6b` (`/v1/embeddings`, 1024 dims) |
| **Images** | SD 3.5 Medium through stable-diffusion.cpp, loaded on demand and released before text resumes |
| **API** | One `ia-gateway` on :8096, one API key, OpenAI-compatible `/v1`; on-demand GPU swap (`grande` ↔ `chico-gpu`) |
| **Selector** | `GET /v1/models` returns the live catalog; `GET /mode` and `POST /swap/...` control the resident GPU model |
| **Agent** | Backend engine for OpenCode, Hermes Agent and Pi, scored on a hidden-grader task matrix |
| **Footprint** | Runs in a Debian LXC on a Proxmox host, or on bare metal |

Measured numbers, the install steps, the model guide and everything that broke
along the way are in [`docs/`](docs/):

- [EXPECTATIONS.md](docs/EXPECTATIONS.md) — **start here**: what to expect and how to use it correctly
- [GATEWAY.md](docs/GATEWAY.md) — **production gateway (:8096)**: live model catalog, GPU switching and client setup
- [HARDWARE.md](docs/HARDWARE.md) — what runs on this card and what cannot
- [BENCHMARKS.md](docs/BENCHMARKS.md) — tokens/second, cold vs warm, agent latency — measured
- [RELEASE-COMPARISON.md](docs/RELEASE-COMPARISON.md) — controlled release comparison and image→text validation
- [MODELS.md](docs/MODELS.md) — which model for which job
- [SETUP.md](docs/SETUP.md) — install from scratch
- [PORTABLE.md](docs/PORTABLE.md) — the second machine: llama.cpp in normal RAM on a GPU-less laptop
- [HERMES.md](docs/HERMES.md) — using it as an agent engine
- [STRATA.md](docs/STRATA.md) — **the 35B engine swap**: what changed, what it was based on, measured comparison, config, traps, rollback
- [LOCAL-STABILITY.md](docs/LOCAL-STABILITY.md) — context, slot and client limits that keep agents stable
- [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — the bugs we hit

> **December 2026 — the 35B engine is Strata.** Through the community gfx803
> port, the large model now runs on Strata v0.2.30 instead of llama.cpp/Vulkan:
> prefill 7,938 tokens **105 → 177 tok/s**, decode **17.9 → 26.9 tok/s**, and a
> 16 K-token agent turn starts in **0.84 s** instead of re-prefilling. Same
> `qwen4-35b-a3b` id, same clients; the port ships its own ROCm gfx803 runtime,
> so the 35B path no longer goes through Vulkan. The 9B, the 4B Portero and
> the embeddings stay on llama.cpp/Vulkan. Numbers, config and the traps that
> cost real time are in [STRATA.md](docs/STRATA.md).

## Latest results

Measured on this machine, raw rows in [`docs/evidence/`](docs/evidence/).
Full tables in [BENCHMARKS.md](docs/BENCHMARKS.md).

### December 2026 — Strata on gfx803, MTP and a 96K window

| What | Measured on the RX 580 |
|---|---|
| 35B MoE prefill, 7,938 tokens | **105 → 177 tok/s** (llama.cpp → Strata) |
| 35B MoE decode | **17.9 → 26.9 tok/s** |
| Cold 1,439-token prompt | **16.1 → 158.5 tok/s** prefill (89.6 s → 9.1 s) |
| Repeated 7,938-token prefix | **99–429 ms** (7,933 of 7,937 tokens reused) |
| MTP speculative decoding (`draft-mtp`, n=2) | code 400 tok **18.8 → 26.6 tok/s**; edit **18.6 → 24.8 tok/s** |
| 96K context | prefill ~190 tok/s, linear: 61,860-token cold prompt 322 s; warm prefix 0.45 s; decode 20–25 tok/s |
| Quality battery (12 graded tasks) | **12/12** direct and **12/12** through Hermes; median 10.2 s direct vs 58.6 s through Hermes |
| Hermes compression at 60K tokens | **241.1 s**; 28,776 tokens reclaimed; whole turn 289.7 s |

Details: [STRATA.md](docs/STRATA.md) and
[BENCHMARKS.md](docs/BENCHMARKS.md#strata-on-gfx803--2026-12-14).

### October 25–26 — agent matrix and model choices

**Agent task matrix** — five coding/extraction tasks scored by hidden graders,
same tasks for every model:

| Model | OpenCode 2.1.2 | Hermes | Role now |
|---|---:|---:|---|
| **Ornith 1.5 35B-A3B** | **39/40** | **39/40** | OpenCode default; reasons, so slower short chats (38.7 s) |
| Qwen3.6-35B-A3B (+ `ngram-mod`) | 38/40 | 38/40 | fast fallback, no reasoning (short chat 7.6 s) |
| Ornith 1.5 9B | — | 37/40 | Hermes default |

**Qwen3.6-35B-A3B on 8 GB:** 7.2 GB VRAM at a 64 K context with
`--n-cpu-moe 30`; prefill ~240 tok/s, decode 18.8 tok/s, cold load 21.5 s.
The same real OpenCode task (write `semver.py` + tests) went from **805 s**
with the old Qwen3-30B setup to **244 s, 23/23 tests passing**.

**Speculative decoding (`ngram-mod`):** returning an edited file goes from
17.0 to **27.4 tok/s**, with no draft model and no extra VRAM.

**Smaller agent prompt:** OpenCode's first request went from 32,463 to
18,231 tokens by trimming client-side skills and tools.

**Images:** SD 3.5 Medium at 512² for drafts (61–74 s) and 768² for finals
(135 s). SD 1.5 was retired on 2026-11-08.

Qwen2.5 7B, Qwen2.5 Coder 7B and Qwen3-30B-A3B were removed on 2026-10-26;
the `general` and `code` aliases now point at Ornith 9B and Qwen3.6, so old
clients keep working. See [CHANGELOG.md](CHANGELOG.md).

## What it actually feels like

Measured on this machine, not estimated (October 6–8 runs with the model set
of that week; the image row is from the October 22 release comparison). Same
prompt, same model, two states:

| Situation | Wall time |
|---|---:|
| **Warm** API call, model already loaded | **3.1 – 14.1 s** |
| **Cold** API call, right after a model swap | **11.0 – 55.0 s** |
| First message to an agent, new session | **~161 s** |
| Every later message in that same session | **~21 – 25 s** |
| Chat right after an image generation, 23K-token conversation | **1.8 – 2.1 s** |

**Row 1 vs row 2 is the swap** — 7.9–38.5 s to restart llama-server with new
weights. With short prompts, generation speed was the same in both states
(21–99 tok/s): the cold request paid the loading cost, not slower decoding. Keep
one model loaded for the whole session and you live in row 1.

**Row 2 vs row 3 is the agent, not the GPU.** Hermes sends a **~20,100-token
prompt** (55 KB of identity plus 27 tool schemas), so the model spends ~124 s
reading your sentence before answering it in ~2.5 s. Prompt caching collapses
that to 25–71 tokens on turns 2+, and ~11.7 s of every turn is the agent CLI
restarting per invocation.

**The last row is the KV cache surviving an image.** Since v0.4.0 the router
restores the conversation before answering, instead of re-reading 23K tokens
(~208 s before the fix). See
[RELEASE-COMPARISON.md](docs/RELEASE-COMPARISON.md).

Full breakdown:
[BENCHMARKS.md](docs/BENCHMARKS.md) ·
[What to expect and how to use it](docs/EXPECTATIONS.md).

## Quick start

```bash
./setup.sh
```

The script checks your GPU, Vulkan driver, RAM and disk, builds what is
missing, installs the systemd units and starts the router. Image services stay
off at boot; the router starts them when an image is requested. It refuses to
proceed if your hardware cannot run the stack — see
[HARDWARE.md](docs/HARDWARE.md) for the exact requirements.

On the reference LXC the same stack is fronted by `ia-gateway` on :8096 with
the catalog above — see [GATEWAY.md](docs/GATEWAY.md). The standalone router
started by `setup.sh` listens on :8090.

Then:

```bash
export IA_API_KEY=your-key
curl http://127.0.0.1:8090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $IA_API_KEY" \
  -d '{"model":"ornith-1.5-9b-q4_k_m",
       "messages":[{"role":"user","content":"Hello"}]}'
```

## Picking a model

Ask the gateway what it serves and which GPU mode is active:

```bash
curl -s http://<gateway-host>:8096/v1/models
curl -s http://<gateway-host>:8096/mode       # grande (default) or chico-gpu
```

| Model id | Backend | Context | Use it for |
|---|---|---:|---|
| `qwen4-35b-a3b` | GPU, Strata gfx803 port | 98,304 | default workhorse for OpenCode and Hermes: agents, code, vision, long prompts; 20–25 tok/s, 1 slot |
| `ornith-9b` | CPU, llama.cpp | 65,536 | background work, ~7.5 tok/s |
| `ornith-9b-gpu` | GPU on demand, llama.cpp/Vulkan | 65,536 | fast 9B when the 35B is swapped out, ~29 tok/s |
| `qwen3.5-4b` | CPU, llama.cpp | 65,536 | gatekeeper, ~13 tok/s |
| `qwen3-embedding-0.6b` | CPU, llama.cpp | 8,192 | `/v1/embeddings`, 1024 dims |

The gateway swaps the GPU between `qwen4-35b-a3b` (`grande`, boot default) and
`ornith-9b-gpu` (`chico-gpu`) on demand; image generation (SD 3.5 Medium,
:8086) is a separate service and not part of the chat catalog. The standalone
`router.py` catalog (Qwen2.5 Coder 1.5 B, Qwen2.5-VL 3 B, Ornith 1.5 9 B,
Qwen3.5 9 B, Gemma 4 26B-A4B, Qwen3.6-35B-A3B, Ornith 1.5 35B-A3B) remains
documented in [MODELS.md](docs/MODELS.md) for single-machine installs.
Gateway setup, switching and client config: [GATEWAY.md](docs/GATEWAY.md).

## Repository layout

```
router.py              OpenAI-compatible router: swaps models on demand
image-mcp.py           Image generation bridge
clients/ia-imagen      CLI to generate an image and save it locally
clients/ia-models      CLI listing every model, grouped by category
scripts/hero-demo.sh   The script behind the video above — run it yourself
scripts/bench-*.py     Reproducible benchmarks behind the numbers in docs/
scripts/bench-agents/  Agent task matrix (OpenCode + Hermes) with hidden graders
scripts/bench-spec/    Speculative decoding and Bonsai 27B measurements
systemd/               The units that run the stack
docs/                  Hardware notes, benchmarks, setup, gotchas
setup.sh               One-shot installer
```

## Credits and licence

- **[Strata](https://github.com/Niko1221/Strata)** — MIT, by its author. The
  inspiration for this project's scope and packaging, and since December 2026
  the engine for the 35B MoE through the community gfx803 port (credits in
  [NOTICE](NOTICE)). Not a fork; no Strata source code is present here.
- **[llama.cpp](https://github.com/ggml-org/llama.cpp)** — inference engine for
  the smaller text/vision models (1.5 B–9 B).
- **[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp)** —
  the image engine.
- **[Qwen](https://qwen.ai/)**, **Google DeepMind (Gemma 4)**, **Ornith**,
  **ISTA-DASLab** — model families used here; each carries its own licence.

This repository is source-available under **MITNC-1.0** (MIT + No Claude, by
[the-shop/mitnc](https://github.com/the-shop/mitnc)): MIT-style terms for
everyone except Anthropic, PBC — see [LICENSE](LICENSE). It is not OSI open
source. Model weights are **not** included and keep their own licences.
