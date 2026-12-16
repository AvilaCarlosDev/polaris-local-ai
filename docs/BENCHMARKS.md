# Benchmarks

All numbers below were measured on the machine described in
[HARDWARE.md](HARDWARE.md): Ryzen 5 5600G, 32 GB RAM, Radeon RX 580 2048SP
(8 GB), Mesa RADV, Debian 13.

Nothing here is quoted from a vendor or another project.

The original tables below describe the October 6–8 runs. See the
[October 22 controlled release comparison](RELEASE-COMPARISON.md) for the
same-day router A/B, memory samples and image→text regression checks, and the
[October 23 post-maintenance comparison](RELEASE-COMPARISON.md#post-maintenance-comparison--2026-10-23)
for the same six models re-measured after the OS/kernel updates (no regression,
all historical numbers reproduced within ~1 %).

> **Just trying it out?** Read [EXPECTATIONS.md](EXPECTATIONS.md) first — it
> turns these tables into plain expectations for your first hour of use.

## Method

**Text.** `POST /v1/chat/completions`, `temperature: 0`, `max_tokens: 300`,
one fixed prompt (~60 tokens in, ≈300 tokens generated).

Every model is measured in **two states**, with an identical request in each:

- **Cold** — first request after a different model was in use. The router
  restarts llama-server with the new weights, so wall time includes the swap.
- **Warm** — the same request while the model is still resident.

`tok/s` is decode throughput from llama-server's own `print_timing` —
generation only. Wall time additionally includes prompt pre-fill, the model
swap and network.

> These are **raw API** numbers, not what a person experiences through an
> agent — see
> [Latency through an agent](#latency-through-an-agent-what-you-actually-feel),
> where the prompt is 20,109 tokens.

**Agent end-to-end.** `hermes chat -Q -m <model> -q "..."`, wall clock from
process start to final line. This measures the whole chain: Hermes CLI boot,
prompt assembly, router, model and reply.

**Images** are end-to-end wall time for a 512×512 PNG, from CLI invocation to
file on disk.

## Text models

Measured with the cold/warm method below: **warm** is a request while the model
is already resident, **cold** is the same request right after a swap.

| Model | tok/s | Warm (loaded) | Cold (after swap) | Swap cost |
|---|---:|---:|---:|---:|
| `qwen2.5-coder-1.5b-instruct-q4_k_m` | **99.2** | **3.1 s** | 11.0 s | 7.9 s |
| `qwen2.5-vl-3b-instruct-q4_k_m` | **66.4** | **4.4 s** | 14.9 s | 10.2 s |
| `qwen2.5-7b-instruct-q4_k_m` | **34.2** | **8.8 s** | 24.3 s | 15.2 s |
| `qwen2.5-coder-7b-instruct-q4_k_m` | **34.3** | **8.8 s** | 24.4 s | 15.4 s |
| `ornith-1.5-9b-q4_k_m` | **28.0** | **10.9 s** | 26.3 s | 15.2 s |
| `qwen3-30b-a3b-instruct-2507-q4_k_m` | **21.3** | **14.1 s** | 55.0 s | 38.5 s |

What the table says:

- **The 1.5 B coder is the speed model.** 99 tok/s is well past the point where
  text appears faster than you can read it — 300 tokens in 3.1 s.
- **The 30 B MoE works, and 21.3 tok/s is usable**, but it is the slowest of
  the set. With 18.6 GB of weights against 8 GB of VRAM, most of it is being
  served from system RAM. That is the trade-off for running a 30 B model on
  this card at all — and 32 GB of RAM is what makes the trade possible. Its
  **38.5 s swap is also the worst in the set**; pin it if you use it often.
- **Swapping costs 7.9–38.5 s, i.e. it doubles or triples the answer time.**
  If a workflow hops between models constantly, it pays that on every hop.
- **None of this is the agent's bottleneck.** Through Hermes the first message
  costs ~161 s because of a 20 K-token prompt, and later turns still cost
  ~21–25 s of fixed CLI overhead. See
  [Latency through an agent](#latency-through-an-agent-what-you-actually-feel).

## Cold vs warm — the same model, two states

The table above mixes two different situations, so here is how each number was
produced. For every model: one request **immediately after a swap**, then an
**identical** request while it was still resident. Same prompt,
`temperature: 0`, `max_tokens: 300` (≈300 tokens generated in both cases).

Decomposition of one row (`qwen2.5-7b`) — the pattern holds for all six:

```
COLD    wall 24.3s = swap 15.2s + prefill 0.36s (63 tok) + decode 8.72s (300 tok @ 34.3 tps)
WARM    wall  8.8s = swap  0.0s + prefill 0.04s ( 1 tok) + decode 8.73s (300 tok @ 34.2 tps)
```

Three facts fall out of this:

1. **The swap is the entire difference.** Every row's cold/warm gap equals the
   swap cost to within a few tenths of a second. Each cold run logged
   `llama_server: model loaded`; each warm run did not.
2. **Generation speed is identical in both states** — 99.1 vs 99.2, 65.8 vs
   66.4, 34.3 vs 34.3 tok/s. A cold model is not slower to generate; it is slow
   to *arrive*.
3. **The KV cache does its job.** Warm prefill drops from 42–63 tokens to
   **1 token** (4 for `ornith`), i.e. the prompt prefix is fully reused. Only
   the new input is evaluated.

Practical consequence: **a model that is already loaded answers 2.4–3.9×
faster than the same model after a swap** (11.0 → 3.1 s for the 1.5 B coder,
55.0 → 14.1 s for the MoE). Stay on one model per session.

## Why the large model must not be forced into VRAM

The earlier router template pinned `-ngl 99 --threads 4`. On the 18.6 GB MoE
that fills VRAM to roughly 99.4% and the card thrashes. Measured while tuning
the router:

| Configuration | tok/s |
|---|---:|
| `-ngl 99` (forced, VRAM 99.4% full) | **8.12** |
| default layer auto-fit (leaves ~1 GiB for the KV cache) | **22.26** |

Nearly a 3× difference. The router's `MODEL_ARGS` therefore sets **no `-ngl`
at all** for the MoE and lets llama.cpp decide. It also uses a 64 K context,
`q8_0` K/V cache and 6 threads.

Forcing `-ngl 99` is the single most common mistake on an 8 GB card.

## Image generation

| Model | Warm | With unit swap | Output |
|---|---:|---:|---|
| SD 1.5 (`sd15`) | **27.5 s** | 33.6 s | 512×512, 390 KB |
| SD 3.5 Medium (`imagen`) | **53.3 s** | 70.9 s | 512×512, 374 KB |

Both run through stable-diffusion.cpp on the same Vulkan device, with a 6 GB
VRAM budget.

The two models **share port 8082 and cannot run simultaneously** — the router
stops one and starts the other per request. The historical table above kept the
selected image backend resident. The current release unloads image weights after
generation before resuming text, so repeated image requests pay a reload cost.
See the release comparison for that tradeoff.

## Why stable-diffusion.cpp and not ComfyUI

Asked on r/ROCm. The short answer is the backend, not the engine: ComfyUI runs
on PyTorch, PyTorch has no Vulkan backend, and ROCm does not support Polaris
(this CT does not even have `/dev/kfd`). On this card ComfyUI can only use the
CPU. stable-diffusion.cpp is built on ggml, which has a Vulkan backend, so it
runs on the RX 580 through RADV.

**Method.** `scripts/bench-images.py`, stack stopped, same prompt and seed,
512×512, 20 steps, `euler`, CFG 7 (SD 1.5) / 4.5 (SD 3.5). sd.cpp runs
`sd-cli` once per image, so every sd.cpp number is a **cold** start. ComfyUI
(commit `d91ed5f`, PyTorch 2.14.1+cpu) is started once with `--cpu`; its first
image is cold and the rest are warm. Weights: the Comfy-Org checkpoints for
ComfyUI; for sd.cpp both the production GGUFs and, for SD 1.5, the *same*
fp16 safetensors ComfyUI loads.

| Model | Engine | Device | Weights | Wall per image | Peak RAM |
|---|---|---|---|---:|---:|
| SD 1.5 | **sd.cpp** | **RX 580 (Vulkan)** | Q5_1 GGUF | **26.2 – 26.3 s** (cold) | 0.3 GB |
| SD 1.5 | sd.cpp | RX 580 (Vulkan) | fp16 safetensors | 27.1 – 29.2 s (cold) | 0.3 GB |
| SD 1.5 | ComfyUI | CPU, 6 threads | fp16 safetensors | 126.5 – 126.7 s warm, 139.8 s cold | 6.6 GB |
| SD 1.5 | sd.cpp | CPU, 6 threads | fp16 safetensors | 321.7 – 322.5 s (cold) | 3.7 GB |
| SD 3.5 Medium | **sd.cpp** | **RX 580 (Vulkan)** | Q5_1 + Q4_0 encoders | **55.0 – 67.1 s** (cold) | 1.5 GB |
| SD 3.5 Medium | ComfyUI | CPU, 6 threads | fp8 all-in-one | 277.1 s warm, 313.7 s cold | 23.9 GB |
| SD 3.5 Medium | sd.cpp | CPU, 6 threads | Q5_1 + Q4_0 encoders | 816.5 s (cold, n=1) | 7.5 GB |

What it says:

- **On this card sd.cpp + Vulkan is ~5× faster than ComfyUI**, and that is
  comparing sd.cpp *cold* with ComfyUI *warm*: 26.3 vs 126.5 s on SD 1.5,
  55.0 vs 277.1 s on SD 3.5.
- **It is not that sd.cpp is a faster engine.** On the CPU, ComfyUI wins
  clearly — 126.5 vs 321.7 s on SD 1.5, 277 vs 817 s on SD 3.5. PyTorch's CPU
  kernels are better than ggml's. The advantage is that sd.cpp can use the GPU
  at all.
- **Quantisation is not the trick either.** The same fp16 weights ComfyUI
  loads run in 27–29 s on Vulkan, 1–3 s behind the Q5_1 GGUF.
- **Memory decides whether it fits next to the LLMs.** ComfyUI on the CPU
  computes in fp32: SD 3.5 peaked at 23.9 GB of RAM in a 24 GB CT. sd.cpp
  keeps the weights in VRAM and stays at 1.5 GB of RAM, which is what lets
  the router run SD and a 30 B MoE on the same box.
- **What ComfyUI gives that sd.cpp does not:** the node graph, a huge
  custom-node ecosystem and faster support for new models. On a card with
  working ROCm or CUDA that is the better tool. On Polaris it is a 5× tax.

Raw rows: [`evidence/2026-10-08-sdcpp-vs-comfyui.jsonl`](evidence/2026-10-08-sdcpp-vs-comfyui.jsonl).

## Latency through an agent — what you actually feel

The tables above measure the **API**. Nobody talks to an API directly: an agent
client wraps every call in its own prompt, tools and process. Measured with
Hermes Agent on this machine, there are three layers, and only the first one is
what the previous tables show.

| Layer | Prompt size | Model time | Wall time |
|---|---:|---:|---:|
| **1. Raw API, warm** (curl, model resident) | ~60 tok | 3.0 – 14.1 s | **3.1 – 14.1 s** |
| **2. First message in an agent session** | **20,109 tok** | **~126 s** | **161.3 s** |
| **3. Later turns, same model (cached)** | 25 – 71 tok | **3.7 – 4.8 s** | **21 – 25 s** |

Row 3's *model* time is lower than row 1's only because those replies were
46–60 tokens rather than 300 — the point of the table is the **wall** column:
the agent's model does *less* work than a raw API call and still takes longer,
because prefill and CLI overhead dominate.

### Why the first message costs two minutes

Hermes sends its full system prompt on every call:

```
stable (identity/guidance/skills) :  9,018 B
Tool schemas                     : 46,828 B  (27 tools)
                                   ─────────
                                   ≈ 55 KB ≈ 20,100 tokens
```

Measured on `ornith-1.5-9b`, first turn of a session:

```
prompt eval time = 123,566 ms / 20,109 tokens  (162.74 tok/s)   ← 123.6 s
        eval time =   2,506 ms /     57 tokens  ( 22.34 tok/s)   ←   2.5 s
```

The model answers in 2.5 seconds. It takes **124 seconds to read the question**.
Add a cold model swap (15.2 s measured for `ornith`) and Hermes CLI boot
(11.7 s) and the session opens at **161 s**.

### Prompt caching makes turns 2+ cheap

llama.cpp reuses the KV cache for the shared prefix. Same session, same model,
measured over three consecutive turns:

| Turn | Prompt eval | Decode | Model total | Wall |
|---|---:|---:|---:|---:|
| 1 (cold) | 123.6 s / 20,109 tok | 2.5 s / 57 tok | **126.1 s** | **161.3 s** |
| 2 (cached) | **1.7 s / 25 tok** | 2.0 s / 46 tok | **3.7 s** | **23.4 s** |
| 3 (cached) | **2.2 s / 71 tok** | 2.6 s / 60 tok | **4.8 s** | **24.6 s** |

Turn 2 re-reads **25 tokens instead of 20,109** — a 495× reduction in prefill.
Caching works; the cold-start cost is paid once per session.

### The agent itself costs ~17–20 s per turn

Cache hit or not, wall time never drops below ~21 s. Attribution measured:

- `hermes doctor` (no model call at all): **11.7 s** — pure CLI/process boot.
- Trivial `hermes chat -Q -q "hola"` with a warm cache: **21.5 s** wall for
  ~4 s of model work.

Hermes relaunches its process, spawns MCP servers and writes session state on
**every invocation**. That fixed cost, not the model, sets the floor for
interactive use.

### Six models, each once, through the agent

Each row is a different model, so every row is a cold start (swap + 20 K
prefill), not a warm turn:

| Model requested | Wall | Router actually loaded | Answer |
|---|---:|---|---|
| `qwen2.5-vl-3b-instruct-q4_k_m` | 35.4 s | ✓ correct | correct |
| `qwen2.5-coder-1.5b-instruct-q4_k_m` | 77.3 s | ✓ correct | **wrong** ("Tashkent") |
| `ornith-1.5-9b-q4_k_m` | 144.2 s | ✓ correct | correct |
| `qwen2.5-coder-7b-instruct-q4_k_m` | 202.4 s | ✓ correct | **tool-call JSON, not prose** |
| `qwen2.5-7b-instruct-q4_k_m` | 203.2 s | ✓ correct | correct |
| `qwen3-30b-a3b-instruct-2507-q4_k_m` | 339.9 s | ✓ correct | correct |

**Routing was 6/6 correct** — the router served exactly the model requested
every time. **Content was 4/6**: the two failures are small coder models asked
a factual question under a 27-tool agent prompt. They are not routing bugs,
they are what a 1.5 B coder does with general knowledge. Pick a model for the
job, not for the speed column — see [MODELS.md](MODELS.md).

## KV cache across restarts — slot save/restore A/B

Prompt caching only lives as long as the llama-server process. Every model
swap restarts it, and so does every image generation (SD needs the VRAM).
Since 0.3.0 the router runs llama-server with `--slot-save-path`, dumps each
slot to disk right before the stop and restores it once the same model is
healthy again. Suggested by a reader on r/ROCm; this is the measurement.

**Method.** `scripts/bench-slots.py`, run on the CT against the router.
Same model (`qwen2.5-7b-instruct-q4_k_m`), same 19,648-token prompt (the
repo's own docs plus `router.py`), `temperature: 0`, `max_tokens: 32`. Both
arms go through the *same* restart; the only difference is whether the saved
slot file is deleted before the model comes back. 3 repetitions per cell.

| Path | Slot file | Wall (median, n=3) | Range | Prefilled | Cached |
|---|---|---:|---:|---:|---:|
| swap away → back + request | deleted | 165.8 s | 165.7 – 167.1 s | 19,648 tok | 0 |
| swap away → back + request | **kept** | **5.8 s** | 5.8 – 7.4 s | **1 tok** | 19,647 |
| image (SD 1.5) → chat | deleted | 167.8 s | 167.6 – 167.8 s | 19,648 tok | 0 |
| image (SD 1.5) → chat | **kept** | **7.8 s** | 7.8 – 7.9 s | **1 tok** | 19,647 |

- **28× on a swap, 21× after an image.** What disappears is the prefill:
  160.0 s at ~123 tok/s in every "deleted" run, 0.06 s in every "kept" run.
- **Save and restore are not the cost.** 19,679 tokens → a 572 MB file,
  0.2 s to save and 0.2 s to restore (router log). The rest of the 5.8 s is
  the process restart and 1.4–2.0 s of decode.
- **The first request of a model is unchanged** — 178.7 s here, there is
  nothing on disk yet. The cache pays off from the second visit on.
- **Same model only.** llama-server validates the file against the loaded
  model and context, so the router keys files by model id
  (`<model>-<slot>.bin`). Each warm model costs ~0.6 GB of disk.

Raw rows: [`evidence/2026-10-08-slot-ab.jsonl`](evidence/2026-10-08-slot-ab.jsonl).
Reproduce on your own box (needs root: the "deleted" arm removes files in
`/var/lib/llama-slots/`):

```bash
sudo python3 scripts/bench-slots.py --corpus docs/*.md router.py setup.sh \
  --chars 64500 --reps 3
```

## MoE offload tuning, OpenCode prompt size and Qwen3.6 — 2026-10-25

Raw rows: `docs/evidence/2026-10-25-*`. All runs held the client lock
(`ia-local.sh`) so nothing else touched the single slot.

### 1. Qwen3-30B-A3B: keep attention on the GPU, experts on the CPU

The old flags let llama.cpp auto-fit whole layers (`-ub 512`, no `-ngl`), so
attention for most layers ran on the CPU and long prompts collapsed
(47 tok/s prefill at ~32 K tokens in a real OpenCode session).
`llama-bench` (`-p 512,8192 -n 64`, q8_0 KV, 6 threads):

| Config | pp512 | pp8192 | tg64 |
|---|---:|---:|---:|
| auto-fit, `-ub 512` (old) | 141.9 | 94.3 | 10.1 |
| `-ngl 99 --n-cpu-moe 48 -ub 512` | 139.9 | 102.6 | 20.0 |
| `-ngl 99 --n-cpu-moe 48 -ub 2048` | 139.8 | 146.9 | 19.8 |
| `-ngl 99 --n-cpu-moe 40 -ub 2048` | 150.6 | 150.0 | 22.3 |
| `-ngl 99 --n-cpu-moe 34 -ub 2048` | 159.2 | 152.2 | 23.8 |

`llama-bench` allocates a tiny KV cache, so the winner was re-checked with the
real server (`-c 65536`, ~9.9 K-token prompt):

| `--n-cpu-moe` | VRAM | prefill | decode |
|---:|---:|---:|---:|
| 44 | 6292 MiB | 150.8 | 15.5 |
| **40** | **7743 MiB** | **151.9** | **17.0** |
| 37 | 8116 MiB (spills) | 100.6 | 16.3 |
| 34 | 8122 MiB (spills) | 101.0 | 13.9 |

`router.py` now uses `-ngl 99 --n-cpu-moe 40 -ub 2048` for this model. Through
the router, the 5.6 K-token chat test went from 59.0 s to **39.3 s** and cold
load from 39.5 s to 24.5 s.

### 2. OpenCode's first request was ~32 K tokens

Captured with a stub OpenAI server (`docs/evidence/2026-10-25-opencode-prompt-size.json`):

| | chars | real tokens | skills | tools |
|---|---:|---:|---:|---:|
| Before | 153,320 | 32,463 | 78 | 35 |
| After | 79,952 | 18,231 | 7 | 19 |

What it was: OpenCode also loads every `~/.claude/skills` skill (78, mostly
unrelated to coding, ~14 K tokens), the full Engram `agent` tool profile
(19 tools, ~23 K chars) and context7. Fixes, all client-side:
`OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1`, a `permission.skill` allow-list,
context7 disabled, and Engram started with only the 8 tools its protocol uses
(`--tools=mem_current_project,mem_context,mem_search,mem_get_observation,mem_save,mem_session_summary,mem_update,mem_suggest_topic_key`).
`gentle-orchestrator` (87 K-char prompt) was replaced as default agent by
`gentleman`.

### 3. Same real OpenCode task, three setups

Task: write `semver.py` + pytest tests and run them (`opencode run --auto`,
same prompt each time, 15 min cap).

| Setup | Wall time | First-request prefill | Result |
|---|---:|---:|---|
| `gentle-orchestrator` + Ornith-1.5-9B | >900 s (timeout) | 50,882 tok @ 128 tok/s | test file had a syntax error |
| `gentleman` + Qwen3-30B, old flags, full prompt | 805 s | 32,463 tok @ 47 tok/s | 4/5 pass (accepts negatives) |
| `gentleman` + Qwen3-30B, tuned, slim prompt | 283 s | 18,231 tok @ 96 tok/s | 3/3 pass (negatives not tested) |
| **`gentleman` + Qwen3.6-35B-A3B, slim prompt** | **244 s** | **18,639 tok @ 192 tok/s** | **23/23 pass, SemVer-correct regex** |

### 4. Qwen3.6-35B-A3B (unsloth `UD-IQ4_XS`, 16.5 GiB)

Hybrid linear-attention MoE (`qwen35moe`, the same family as Ornith-1.5-9B),
so the KV cache is small and long prefill holds up. Reasoning disabled with
`--reasoning-budget 0`. Real server, `-c 65536`, ~9 K-token prompt:

| `--n-cpu-moe` | VRAM | prefill |
|---:|---:|---:|
| 40 | 3482 MiB | 236.1 |
| 32 | 6491 MiB | 254.2 |
| 26 | 7909 MiB (spills) | 171.3 |
| 20 | 7824 MiB (spills) | 175.1 |

Router entry uses `--n-cpu-moe 30` (7221 MiB measured once loaded). Chat
through the router: short 7.6 s, 5.7 K-token prompt 32.6 s (prefill
240 tok/s, decode 18.8 tok/s), cold load 21.5 s. It is now OpenCode's default
model. Qwen3-30B-A3B stays registered as the fallback.

## Agent task matrix (4 rounds) — 2026-10-25

Four models × two agent clients × six tasks, scored by hidden graders
(`scripts/bench-agents/`). R1 and R2 run `semver` (R2 repeats R1 to measure
run-to-run variance); R3 adds `bugfix` and `extraccion`; R4 adds `cli` and
`refactor`. OpenCode runs `--agent gentleman` with the slimmed prompt; Hermes
runs `--oneshot`. Cap 900 s per run. Raw rows:
`docs/evidence/2026-10-25-matrix-r1-*.jsonl`, `…-matrix-r2-r4.jsonl`,
combined in `…-matrix-r1-r4-all.json`.

Hidden-grader score per task (time in seconds):

| Model | Client | semver R1 | semver R2 | bugfix | extraccion | cli | refactor |
|---|---|---|---|---|---|---|---|
| Ornith 9B | OpenCode | 10/10 · 267 | 10/10 · 430 | 7/7 · 342 | 10/10 · 165 | 6/7 · 649 | 6/6 · 546 |
| Ornith 9B | Hermes | 10/10 · 371 | 10/10 · 243 | 6/7 · 239 | 10/10 · 46 | 5/7 · 251 | 6/6 · 113 |
| Ornith 9B nothink | OpenCode | 10/10 · 900† | 10/10 · 186 | 7/7 · 269 | 10/10 · 148 | 6/7 · 199 | 6/6 · 652 |
| Ornith 9B nothink | Hermes | 10/10 · 274 | 10/10 · 904† | 6/7 · 230 | 10/10 · 39 | 3/7 · 201 | 2/6 · 272‡ |
| Qwen3-30B-A3B | OpenCode | 10/10 · 323 | 9/10 · 268 | 7/7 · 332 | 9/10 · 231 | 6/7 · 394 | 3/6 · 407 |
| Qwen3-30B-A3B | Hermes | 9/10 · 332 | 9/10 · 325 | 7/7 · 353 | 9/10 · 210 | 6/7 · 341 | 3/6 · 902† |
| Qwen3.6-35B-A3B | OpenCode | 10/10 · 556 | 0/10 · 367§ | 6/7 · 269 | 10/10 · 136 | 6/7 · 319 | 6/6 · 815 |
| Qwen3.6-35B-A3B | Hermes | 10/10 · 224 | 10/10 · 233 | 6/7 · 242 | 10/10 · 83 | 6/7 · 282 | 6/6 · 242 |

† hit the 900 s cap (files were already written and graded).
‡ Hermes exited with an error.
§ wrote correct code (10/10 when graded in place) to `~/.tmp/semver-test/`
instead of the work dir; scored 0 because it ignored the requested location.

Totals:

| Model + client | Score | Mean time per task |
|---|---:|---:|
| Ornith 9B + OpenCode | 49/50 (98 %) | 400 s |
| Ornith 9B nothink + OpenCode | 49/50 (98 %) | 392 s |
| Qwen3.6 + Hermes | 48/50 (96 %) | 218 s |
| Ornith 9B + Hermes | 47/50 (94 %) | 210 s |
| Qwen3-30B + OpenCode | 44/50 (88 %) | 326 s |
| Qwen3-30B + Hermes | 43/50 (86 %) | 410 s |
| Ornith 9B nothink + Hermes | 41/50 (82 %) | 320 s |
| Qwen3.6 + OpenCode | 38/50 (76 %; 38/40 without §) | 410 s |

Findings:

- On bounded tasks Ornith 9B (reasoning on) matches Qwen3.6. Larger total
  parameters did not buy a better score here; long or knowledge-heavy tasks
  were not measured.
- Hermes is about 2× faster than OpenCode with the same model (smaller
  startup prompt); on `extraccion` it is 3–4× faster.
- Reasoning off (`ornith-1.5-9b-nothink`) is fine in OpenCode but loses
  points on the harder tasks in Hermes. Keep reasoning on for Hermes.
- Qwen3-30B-A3B is the weakest: 9/10 on `semver`/`extraccion` and it broke
  the program's output in `refactor` with both clients.
- Run-to-run variance is large (same model and task: 186 s vs 900 s). One run
  per cell is not enough to rank close pairs.

## Speculative decoding and Bonsai 27B — 2026-10-25

Scripts: `scripts/bench-spec/`. Raw rows: `docs/evidence/2026-10-25-qwen36-speculative.jsonl`,
`…-bonsai27b-q1_0.jsonl`. Same server flags as the router entry, port 8085, temperature 0.

**Qwen3.6-35B-A3B, decode tok/s:**

| Task | none | `ngram-mod` | `ngram-simple` |
|---|---:|---:|---:|
| Return an edited ~110-line file | 17.0 (72 s) | **27.4 (47 s)**, 1034/1088 accepted | 25.7 (50 s) |
| New code (Tetris HTML, 2048 tok) | 18.8 | 17.6 | 14.1 |
| Short chat | 15.2 | 18.8 | 19.4 |

`ngram-mod` speeds up edits (the agent's common case) and costs ~6 % on new
code; no draft model, no extra VRAM. The chat difference is noise (nothing was
drafted). `draft-mtp` fails: this unsloth GGUF has no MTP layers. Registered as
the separate router id `qwen3.6-35b-a3b-ud-iq4_xs-ngram`; through the router
the edit task ran at 28.0 tok/s (1036/1088 accepted).

**Bonsai 27B 1-bit** (`prism-ml/Bonsai-27B-gguf`, `Q1_0`, 3.8 GB, Qwen3.6-27B
dense) on mainline llama.cpp Vulkan (build `0c1e570`), all layers on GPU:

| | Bonsai 27B Q1_0 | Qwen3.6-35B-A3B (router flags) |
|---|---:|---:|
| VRAM loaded, `-c 32768` | 5.6 GB | 7.2 GB at `-c 65536` |
| Prefill (llama-bench pp512 / pp4096) | 62.7 / 60.6 tok/s | ~240 tok/s |
| Decode (tg128) | 13.5 tok/s | 17–19 tok/s |
| Edit task, none / `ngram-mod` | 13.0 / 24.0 tok/s | 17.0 / 27.4 tok/s |

It fits and works, but prefill is ~4× slower than Qwen3.6 (dense 27B on a
card with no int-dot or matrix cores; there is no Vulkan `mul_mat_vec` kernel
for `Q1_0` in this build). OpenCode's first request is ~18 K tokens: ~5 min
just to read it. Not adopted; the ternary Bonsai 2 is the same dense 27B
workload and needs PrismML's fork, so it was not pursued. Quality was not
measured.

## Image models on everyday tasks — 2026-10-25

`scripts/bench-images-tasks.py`, through the router, seed 42, five tasks
(product photo, portrait, logo with text, social illustration, landscape).
Raw rows: `docs/evidence/2026-10-25-image-tasks.jsonl`; contact sheets (left to
right: SD1.5 base, SD1.5 tuned, SD3.5 base 512, SD3.5 tuned 768) in
`docs/evidence/2026-10-25-image-tasks/`.

| | SD 1.5 | SD 3.5 Medium 512² | SD 3.5 Medium 768² |
|---|---:|---:|---:|
| Time per image | 33 s | 61–74 s | 135 s |
| Readable text ("POLARIS") | no | yes | yes, odd glyphs |
| Overall | strong red/magenta cast, odd shapes | good drafts; portrait came out soft | best: sharp, natural light |

Use SD 3.5: 512² for drafts, 768² for finals. Two problems found:

- The router only adds SD 1.5's anti-red negative prompt when the prompt has no
  `<sd_cpp_extra_args>`. Any client that sends extra args (even just a seed)
  loses it, which explains the red cast in both SD 1.5 rows here.
- `steps` did not change generation time (SD 1.5: 33 s at 20 and at 30), so it
  is probably not reaching sd-server. Not fixed yet.

## Ornith 1.5 35B-A3B in the agent matrix — 2026-10-26

Same tasks and graders as *Agent task matrix (4 rounds)* (R2–R4: semver,
bugfix, extraccion, cli, refactor). OpenCode was upgraded to **2.1.2** between
runs, so the OpenCode rows were rerun on 2.1.2 for both Ornith 35B and the
current default (Qwen3.6 + ngram); `rondas.sh` now runs OpenCode with
`--standalone` from the work dir (2.x dropped `--dir`). Raw rows:
`docs/evidence/2026-10-26-matrix-*.jsonl`.

Hidden-grader score · seconds:

| Client | Model | semver | bugfix | extraccion | cli | refactor | Total | Time |
|---|---|---|---|---|---|---|---:|---:|
| OpenCode 2.1.2 | Ornith 35B-A3B | 10/10 · 329 | 7/7 · 253 | 10/10 · 112 | 6/7 · 342 | 6/6 · 512 | **39/40** | 1548 s |
| OpenCode 2.1.2 | Qwen3.6 + ngram | 10/10 · 517 | 6/7 · 351 | 10/10 · 78 | 6/7 · 211 | 6/6 · 409 | 38/40 | 1566 s |
| Hermes | Ornith 35B-A3B | 10/10 · 228 | 7/7 · 158 | 10/10 · 62 | 6/7 · 118 | 6/6 · 455 | **39/40** | 1021 s |
| Hermes | Qwen3.6 (2026-10-25) | 10/10 · 233 | 6/7 · 242 | 10/10 · 83 | 6/7 · 282 | 6/6 · 242 | 38/40 | 1082 s |
| Hermes | Ornith 9B (2026-10-25) | 10/10 · 243 | 6/7 · 239 | 10/10 · 46 | 5/7 · 251 | 6/6 · 113 | 37/40 | 892 s |

Ornith 35B is the only model with `bugfix` 7/7 in both clients and matches
Qwen3.6's total time; it reasons, so it spends more output tokens (refactor:
6950 vs 4668 in OpenCode). One run per cell: a one-point gap is within the
run-to-run variance measured on 2026-10-25. Short chat through the router:
38.7 s (short) and 78.9 s (5.7 K-token prompt) because of the reasoning,
against 7.6 s and 32.6 s for Qwen3.6 without reasoning.

Since 2026-10-26 Ornith 35B-A3B is OpenCode's default model; Qwen3.6 stays as
the fast fallback (no reasoning) and Hermes keeps Ornith 9B.

## Verified end-to-end

Confirmed working in one session:

- All 6 text models answered correctly **through the router** (6/6, direct API).
- Both image models produced valid PNGs (2/2).
- The agent selected each requested model correctly (6/6 routing).
- An agent client selected a model, invoked an MCP memory tool and returned a
  correct answer with no human intervention.
- Model swaps happen automatically under the agent — no config edit needed.

## Reproducing

```bash
# text
python3 - <<'PY'
import json, time, urllib.request
# ... see docs/SETUP.md for the endpoint and key
PY

# image
ia-imagen "your prompt" output-name
```

Re-run on your own hardware and add your numbers — a benchmark nobody can
reproduce is a marketing claim.

## MTP speculative decoding on Qwen4-35B-A3B (2026-12-11)

The GGUF ships `blk.40.nextn.*` tensors. Without `--spec-type` llama.cpp logs
them as `unused tensor ... ignoring`; with `--spec-type draft-mtp` it creates a
draft context against the target model and the warning disappears. Drafting is
free in disk and VRAM terms: no side model, ~0.7 GiB extra VRAM.

Method: same three prompts per cell, `temperature 0`, `seed 42`, one warm-up
request first, medians of 3-4 repetitions. Decode in tok/s.

| Workload | Baseline | draft-mtp n=3 | draft-mtp n=2 | draft-mtp n=1 |
|---|---|---|---|---|
| code, 400 tok out | 18.8 | 23.1 | **26.6** | 25.2 |
| code edit, 228 tok out | 18.6 | 21.2 | **24.8** | 23.1 |
| prose, 400 tok out | 18.7 | 16.7 | **20.0** | 21.3 |

Acceptance rate at n=2: 79.8% code, 73.4% edit, 50.4% prose. At n=1 it rises
to ~95% but the shorter draft window wins less per verified step.

Context length matters more than n-max:

| Prompt | Output | Baseline | MTP n=2 | Acceptance |
|---|---|---|---|---|
| ~3.6k tok | 400 tok | 16.8-17.9 | 17.4-19.3 | 50% |
| ~11k tok | 400 tok | 16.2-16.9 | 15.5-16.2 | 40% |

At 11k MTP is a wash. The gain lives in the short- and mid-context turns that
dominate agent tool calls.

**Trap to avoid:** benchmarking with a 1-token answer after a long prompt shows
0% acceptance and makes MTP look catastrophic (6.2 tok/s vs 12.5). The draft
never gets a chance to match. Always measure with a realistic output length.

Shipped config: `--spec-type draft-mtp --spec-draft-n-max 2`.

## Strata on gfx803 — 2026-12-14

The same machine, the same tokenizer, the same prompts, a different engine.
`llama-server` numbers come from its own `print_timing` (`prompt eval time` /
`eval time`); Strata numbers come from `strata generate` and from the engine's
own serve log. `temperature 0`, 128 generated tokens, prompts built by
`strata_tokenizer` from the Qwen4 vocabulary.

| Prompt | Metric | llama.cpp (Swift IQ3_S) | Strata (Swift GSQ-RCO IQ3_S) | Gain |
|---|---|--:|--:|--:|
| 1,439 tok, cold | prefill | 16.06 t/s | 158.5 t/s | 9.9× |
| 1,439 tok | decode | 14.55 t/s | 27.1 t/s | 1.9× |
| 7,938 tok | prefill | 104.9 t/s | 177.0 t/s (Swift pack: 179.7) | 1.7× |
| 7,938 tok | decode | 17.86 t/s | 26.9 t/s (Swift pack: 25.7-27.1) | 1.5× |
| 7,907 tok, CLI (4 chunks) | prefill | — | 193.3 t/s | — |

The cold row is the one that changes how the box feels: llama.cpp spends
89.6 s getting through a 1.4 K prompt, Strata 9.1 s.

**Prefix reuse through the OpenAI server** (the number that matters for an
agent). Same 7,938-token prompt sent twice with `--conversation-cache-mib 2048`:

| | prefill | wall |
|---|---|--:|
| first request | 44.8 s (177 t/s) | 49 s |
| repeated request | **99–429 ms** (7,933 of 7,937 tokens reused) | 4–5 s |

In a real Hermes turn at 16 K tokens of context the engine reported
15,953 of 15,992 tokens reused: **0.84 s of prefill** and 30.2 tok/s decode,
against the ~180 s per turn this stack used to pay at that size.

**Vision** (elastic CPU tower, BF16 mmproj): a 700×220 PNG invoice transcribed
exactly in 12.8 s direct and 11-15.4 s through the router (GSQ-RCO and Swift packs).

**What the 33-case agent battery measured** (10 Hermes profiles, one case per
skill): 32/33 exit 0, median 54 s. Total wall 2,212 s → 3,211 s against the
2026-12-11 baseline, but that baseline ran with thinking disabled and a warm
prompt cache; the cases with real context all improved (`investiga-doc`
293.8 → 173.5 s, `sandbox-escribe` 159.3 → 83.5 s, `harry/paleta` 167.1 →
39.4 s), and the ones that got slower are the ones that now do the work
instead of describing it.
Details and the single failure in [STRATA.md](STRATA.md#9-agent-battery-what-actually-changed-for-the-office).

**Do not compare these rows to the October tables above**: those were taken
with different models and a smaller context. The only apples-to-apples pair is
the two columns here, measured back to back on 2026-12-14.

## 96K on Strata, and the same work through Hermes — 2026-12-16

Three questions were measured on the reference machine after the engine swap:
how cost grows with prompt size on Strata, how much of that an agent turn
actually feels, and what a Hermes context compression costs at the new window.

Config at the time: gateway advertises `qwen4-35b-a3b` at 98,304; Hermes
`context_length: 98304`, `compression.threshold_tokens: 60000`,
`protect_last_n: 8`, `protect_first_n: 3`. Raw rows:
[`evidence/2026-12-16-gateway-scale.txt`](evidence/2026-12-16-gateway-scale.txt),
[`evidence/2026-12-16-battery-direct.jsonl`](evidence/2026-12-16-battery-direct.jsonl),
[`evidence/2026-12-16-battery-hermes.jsonl`](evidence/2026-12-16-battery-hermes.jsonl),
[`evidence/2026-12-16-summary-direct.txt`](evidence/2026-12-16-summary-direct.txt),
[`evidence/2026-12-16-hermes-compression.log`](evidence/2026-12-16-hermes-compression.log).

### Prefill scales linearly to 96K; cache hits are near-free

Direct to the gateway, same request repeated (cold = prefix not cached, warm =
prefix parked in the conversation cache). Output capped at 8 tokens so the
number is prefill, not generation.

| Prompt tokens | Cold wall | Cold prefill | Warm wall | Cached | Decode |
|---:|---:|---:|---:|---:|---:|
| 113 | 3.8 s | 38 t/s (overhead) | 0.64 s | 109 | 12–15 t/s |
| 3,890 | 23.2 s | 179 t/s | 0.41 s | 3,886 | 19–25 t/s |
| 15,513 | 145.2 s | 108–188 t/s | 1.02 s | 15,509 | 20–23 t/s |
| 30,966 | 167.1 s | 188 t/s | 0.82 s | 30,962 | 25 t/s |
| 61,860 | 322.1 s | 193 t/s | 0.45 s | 61,856 | 25 t/s |

Cold prefill settles at **~190 t/s** and is linear: 62K tokens is 5 m 22 s,
and a 96K prompt would be ~8.5 min of prefill before the first token. Warm
prefix reuse is ~100% and sub-second; decode holds 20–25 t/s at every size —
the window increase buys room, not a slower generator.

### One quality battery, run twice

Twelve graded tasks chosen from the jobs this stack does: Python (write,
fix a bug, trace), JSON tool call, SQL, arithmetic and multi-step word
problem, instruction following (exact 3 bullets, uppercase), Spanish office
work (summary, CSV total), needle-in-haystack and a logic question. Same
prompts and graders both ways; direct = gateway, Hermes = `hermes chat
--oneshot -Q` with default profile, one fresh session per item.

| | Direct | Through Hermes |
|---|---:|---:|
| Score | **12/12** | **12/12** |
| Median per task | **10.2 s** | **58.6 s** |
| Range | 2.9–20.6 s | 46.9–98.5 s |
| Total (12 tasks) | 120.3 s | 764.7 s |

The 48 s gap is not model speed. Hermes sends **14,911–16,406 tokens** on a
first turn (identity, rules, tool schemas) against 60–100 for the bare prompt,
boots the CLI for ~5 s per invocation, and the fixed prefix is only partially
reused across fresh sessions (see below). On the needle item, warm in-session,
Hermes answered in 59.2 s where the bare model took 11.0 s; the difference is
entirely the agent scaffold.

### What a Hermes compression costs at 60,000 tokens

Measured end to end on a real multi-turn Hermes session (15:01–15:06,
`evidence/2026-12-16-hermes-compression.log`). A large document turn was placed
in the compressible middle of the conversation; the trigger is Hermes' own
pre-API gate.

| | Measured |
|---|---:|
| Request that crossed the gate | 61,063 est. tokens (threshold 60,000) |
| Compressor call (`llm_summary`, 1 chunk) | **239.4 s** |
| Total compression (build + call + commit) | **241.1 s** |
| Tokens reclaimed | 28,776 (34,755 → 5,979 in the rewritten span) |
| Messages | 9 → 7 |
| Request after compaction | 21,775 tokens; answer in 48.1 s (65% cache) |
| **Whole turn wall** (compress + answer) | **289.7 s** |

Two behaviours worth knowing, both observed in the same run:

- **A turn with nothing compressible is skipped cheaply.** At 7 messages the
  gate fired (`61,027 >= 60,000`) and the compressor returned *"made no
  progress"* in 27 ms, because `protect_last_n: 8` still covered the big
  message. The next turn, with 9 messages, compressed normally.
- **The first turn never compresses.** One 79,753-token user message (3
  messages on record, all inside `protect_first_n: 3`) went straight to the
  engine: **583.1 s** wall, 11% cache, no compression attempt succeeded.
  Under a 96K window it completes; it does not get cheaper.

The cost is dominated by the summary generation itself, not by re-reading the
conversation: the auxiliary prompt was only 3,702 tokens yet took 239 s, so
Hermes is letting the summariser write a long summary. At one compression per
~40K tokens of new conversation, `threshold_tokens: 60000` means a ~5-minute
pause roughly once per long session — expensive, but far cheaper than the
73,728-token floor that `threshold: 0.6` alone would impose at 98,304.

### Cross-session prefix reuse is partial

Within one session, repeated turns hit 99–100% cache at 1–11 s. Across fresh
sessions the fixed Hermes prefix (about 14.9K) was reused at 99–100% only when
the immediately previous session shared the same base prompt; when the parked
conversation on the slot had a different/older prefix, reuse dropped to
**8,829 of 14,188 (62%)** or **14,267 of 60,886 (23%)**, and each task paid
40–295 s of re-prefill. The 2 GiB conversation cache holds roughly 45K tokens
of parked KV, shared by all sessions; there is no per-session pinning.

Practical consequence: **continue a session instead of starting a new one per
task** when the base prompt matters, and do not raise
`--conversation-cache-mib` without checking RAM first — the LXC has ~13 GiB
free with the 35B resident and the host only ~6 GiB. This is the single
largest remaining latency cost on the agent path.

### What was not run, and why

`scripts/bench-release.py`, `bench-slots.py` and the OpenCode agent matrix
target the older llama.cpp router on :8090 (not the gateway on :8096) and the
retired model set; running them would measure a stack that no longer exists.
The 33-case Hermes office battery already lives in
[STRATA.md](STRATA.md#9-agent-battery-what-actually-changed-for-the-office).
