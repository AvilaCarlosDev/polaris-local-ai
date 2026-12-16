# Strata on gfx803: the 35B engine swap

On 2026-12-13/14 the production 35B engine on `venator` moved from llama.cpp
to **Strata**, through the community gfx803 port. The small models, the router,
the Portero, the embeddings and every Hermes profile kept running on
llama.cpp; only the big model changed engines.

This document records what the change is, what it was based on, how the two
engines compared on this exact machine, the configuration that works, the
traps we hit, and how to roll back.

Nothing here is quoted from the port's own README. Every number was measured
on this machine with the prompts and commands listed below.

---

## 0. Why switch, and what it bought

llama.cpp works on gfx803, but the 35B path on this card is bounded by two
things: experts are streamed from system RAM on every token, and the prompt
cache belongs to a slot, so a client reset pays the prefill again. On a
6-core CPU with an 8 GB Polaris card that is about 105 t/s prefill and
18 t/s decode at 65K — usable, but every long agent turn starts cold.

Strata changes the placement, not the model. 10.45 GiB of experts stay pinned
in RAM, the hot experts live in a VRAM cache and the rest move over PCIe, the
KV cache is int8 at 96K, and the conversation cache survives across requests.
On this exact box that means:

- **prefill** 7,938 tokens: 105 → 177 t/s (**1.7×**)
- **decode**: 17.9 → 25.7–27.1 t/s (**1.5×**)
- **agent turn**: a 16K-token conversation starts in **0.84 s**
  (15,953 of 15,992 tokens reused instead of re-read)
- **context**: 65,536 → 98,304 tokens, with prefix reuse in 99–429 ms for a
  repeated 7,938-token prompt
- **vision**: an invoice read in 11–15 s through the same endpoint

Scaling was re-measured on 2026-12-16, after the gateway and Hermes were
aligned to the real 98,304 window: cold prefill is linear at **~190 t/s** to
62K tokens (5 m 22 s at 61,860), warm prefix reuse is 0.4–1.0 s, and decode
holds 20–25 t/s at every size. Through an agent, though, the engine is no
longer the bottleneck: Hermes adds a fixed ~15K-token base prompt, a
partial cross-session cache and a ~4-minute compression at the 60K threshold.
Details and raw rows: [BENCHMARKS.md](BENCHMARKS.md#96k-on-strata-and-the-same-work-through-hermes--2026-12-16).

What it costs: ~13 GiB of RAM stays resident, a cold start is slow by design
(the engine loads experts before it answers), and the CPU expert pool takes
the cores the small models need, so it is capped at `--pool-workers 3` when
the 9B/4B run beside it. If your card is gfx803 and your CPU has six cores,
these are the numbers to expect; more RAM lets the resident set grow.

---

## 1. What changed

| | Before (llama.cpp) | After (Strata) |
|---|---|---|
| Engine | `llama-server` (`/opt/llama.cpp-new`) | Strata v0.2.30, engine 0.1.79 |
| 35B weights | Swift-Qwen4-35B-A3B IQ3_S (ukisai finetune) | Swift-Qwen4-35B-A3B **GSQ-RCO IQ3_S** (ukisai finetune, GSQ-RCO quant) |
| Expert routing | `--n-cpu-moe 36`, experts read from RAM/page cache per token | `--resident-experts`: 10.45 GiB of experts pinned in RAM, GPU cache of ~2,100 experts, PCIe DMA for the rest |
| Speculative decoding | MTP draft layer (`--spec-type draft-mtp --spec-draft-n-max 2`) | MTP `blk.40` native (`--spec 3 --spec-min-p 0.5`) + draft vocab table |
| KV cache | `q4_0` / `q4_0` | `--kv int8` |
| Context | 65,536 | 98,304 |
| Prompt reuse | llama-server prompt cache per slot | RAM conversation cache (2 GiB) + prefix reuse |
| Vision | F16 mmproj on the CPU (`--no-mmproj-offload`) | `strata-vision`, elastic CPU tower (mmproj BF16, 861 MB) |
| Runtime | distro ROCm/Vulkan stack | self-contained bundle with its own `ld-linux`, glibc and a gfx803 ROCm runtime |
| Service | `ia-35b.service` | `ia-strata.service` |

Unchanged: `ia-9b` (Ornith 9B, 8082), `ia-4b` (Qwen3.5 4B Portero, 8083),
`emb-cpu` (Qwen3 Embedding 0.6B, 8085), `ia-gateway` (8096), every Hermes
profile, the office bridge and the n8n triage workflow.

## 2. What we based this on

- **Strata** itself: <https://github.com/Niko1221/Strata> (MIT). Local
  inference engine with an OpenAI/Anthropic-compatible server, native MTP
  drafting, per-layer token embedding (PLE) tables and a GPU expert cache.
- **The gfx803 port**: <https://github.com/vramcalculator/strata-gfx803>,
  release `v0.1.0`, bundle `strata-v0.2.30-gfx803-linux-x86_64` (123 MB). It
  packages the engine plus a gfx803 ROCm runtime, so neither Docker nor a
  system ROCm install is needed. Its `docs/SERVE.md` is the source of the
  96K agentic recipe reproduced in §5.
- **The ROCm gfx803 runtime**: <https://github.com/Schaka/rocm-gfx803>,
  bundled inside that release.
- **The weights**: `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` (GSQ-RCO mixed
  precision quant, IQ3_S 16.61 GB + n-gram Q8_0 PLE table 21.76 GB) and later
  `ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF` (the production finetune, same
  quant recipe; its n-gram table is byte-identical to the ISTA one, verified
  by SHA-256).
- **Upstream status**: gfx803 is not supported upstream (issue #2768 closed as
  `not_planned`, PR #8648 closed unmerged). There will be no official
  prebuilt engine for this card; the community port is the only path.

## 3. Hardware and host layout

`venator` (Proxmox VE): Ryzen 5 5600G (6C/12T), 30 GB RAM, Sapphire Radeon
RX 580 2048SP 8 GB, `amdgpu`, PCI `10:00.0`, gfx803. Debian 13 container
`ia` (LXC 103): 10 cores, 28 GB RAM, 6 GB swap, NVMe storage.

The container needs three devices, including `/dev/kfd` (absent by default):

```ini
# /etc/pve/lxc/103.conf
dev0: /dev/dri/renderD128
dev1: /dev/dri/card0
dev2: /dev/kfd
memory: 28672
swap: 6144
```

`/dev/kfd` is what the HIP runtime opens. Without it every engine start dies
with a runtime error, and no error message points at the missing device.

## 4. Measured comparison (same machine, same prompts)

Method: `strata generate` (token ids in, text out) against `llama-server`'s own
`print_timing`, with prompts built from the same tokenizer, `temperature 0`.
Prefill is prompt processing (`prompt eval time`), decode is generation.

| Prompt | Metric | llama.cpp | Strata (GSQ-RCO) | Strata (Swift) | Gain |
|---|--:|--:|--:|--:|--:|
| 1,439 tokens (cold start) | prefill | 16.06 t/s | 158.5 t/s | — | 9.9× |
| 1,439 tokens | decode | 14.55 t/s | 27.1 t/s | — | 1.9× |
| 7,938 tokens | prefill | 104.9 t/s | 177.0 t/s | 179.7 t/s | 1.7× |
| 7,938 tokens | decode | 17.86 t/s | 26.9 t/s | 25.7-27.1 t/s | 1.5× |
| 7,907 tokens (CLI, chunked) | prefill | — | 193.3 t/s | — | — |

The engine is not sensitive to which of the two finetunes you pack: same
prefill, decode within noise. What does change is behaviour, and that is the
reason the production finetune is the one packed (see §9).

Through the OpenAI server (what Hermes sees), with the conversation cache on:

| Prompt | Result |
|---|---|
| 7,938 tokens, first time | prefill 177 t/s (44.8 s) |
| 7,938 tokens, repeated | **99–429 ms** (7,933 of 7,937 tokens reused) |
| 16 K-token agent turn | prefill 0.84 s (15,953 of 15,992 reused), decode 30.2 t/s |
| 29 K-token cold turn | prefill 165 t/s (175 s) — a full cold prefill is the worst case |

The 16 K row is the one that matters: the reported pain was ~180 s of
prefill per turn at 15–19 K tokens. With Strata that turn starts in under a
second.

Vision, through the gateway (`POST /v1/chat/completions` with a base64 PNG):
12.8 s direct and 15.4 s through the gateway for a 700×220 invoice picture;
the transcription was exact, including the invoice number.

## 5. Configuration that works

`/var/cache/ai/strata/cfg.json` (paths shortened here):

```json
{
  "exe": ".../strata-v0.2.30-gfx803-linux-x86_64/run-strata.sh",
  "args": [
    "--pack", ".../q4/swift_iq3s/pack",
    "--native", ".../q4/swift_iq3s/trunk40.gguf",
    "--native-dense-gguf", ".../q4/swift_iq3s/trunk40.gguf",
    "--ple-gguf", ".../models/Qwen4-35B-A3B-ngram-Q8_0.gguf",
    "--expert-profile", ".../q4/swift_iq3s/expert-profile.bin",
    "--expert-cache", "auto",
    "--resident-experts",
    "--mtp", ".../q4/swift_iq3s/mtp-rt-blk40",
    "--mtp-draft-vocab", ".../data/draft_vocab_en.bin",
    "--spec", "3", "--spec-min-p", "0.5",
    "--kv", "int8", "--prefill", "2048",
    "--max-context", "98304", "--vram-reserve-mib", "576",
    "--conversation-cache-mib", "2048",
    "--ple-row-cache", "262144",
    "--pool-workers", "3",
    "--vision"
  ],
  "cwd": ".../strata-tools",
  "tokenizer": ".../q4/swift_iq3s/pack/tokenizer",
  "model_name": "qwen4exp_q4_lite",
  "aliases": ["qwen4-35b-a3b", "qwen4-35b-a3b-gfx803"],
  "reasoning_budget_tokens": 2048,
  "env": {
    "STRATA_ARENA_PIN_GIB": "none",
    "STRATA_ARENA_LOCK": "0",
    "STRATA_PIN_GUARD": "0",
    "STRATA_RESIDENT_HEADROOM_GIB": "1.5",
    "STRATA_WATCHDOG_S": "180",
    "STRATA_DROP_CACHE_ON_EXIT": "1"
  },
  "vision": {
    "exe": ".../run-strata-vision.sh",
    "mmproj": ".../models/mmproj-Qwen4-35B-A3B-BF16.gguf",
    "model": ".../q4/swift_iq3s/trunk40.gguf",
    "gpu": false,
    "elastic": true,
    "elastic_idle_s": 15,
    "max_tokens": 300,
    "threads": 4
  }
}
```

The alias list is what makes the swap invisible to clients: the gateway and
every Hermes profile still ask for `qwen4-35b-a3b`.

## 6. Setup, from a bare container

```bash
# 1. runtime (123 MB bundle, no Docker, no system ROCm)
curl -fL -o strata.tar.gz \
  https://github.com/vramcalculator/strata-gfx803/releases/download/v0.1.0/strata-v0.2.30-gfx803-linux-x86_64.tar.gz
tar -xzf strata.tar.gz

# 2. tools (the engine's own packing scripts)
git clone --depth 1 --branch v0.2.30 https://github.com/Niko1221/Strata.git strata-tools

# 3. weights (16.61 GB shard + 21.76 GB PLE table) and the vision tower
#    shard 2 of the GGUF is the PLE table: skip it, use the Q8_0 table instead
curl -fL -O .../Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf
curl -fL -O .../ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf
curl -fL -O .../mmproj-Qwen4-35B-A3B-BF16.gguf

# 4. pack: split the trunk, build the expert pack, build the profile, extract MTP
python3 strata-tools/terminal/tools/qwen4_split_gguf.py --gguf <shard1> --out <out>/trunk40.gguf
python3 strata-tools/terminal/tools/iq_pack.py --gguf <out>/trunk40.gguf --out <out>/pack --compat-bf16
python3 strata-tools/terminal/tools/make_profile.py --no-base --n-layer 40 --n-expert 256 --out <out>/expert-profile.bin
python3 strata-tools/terminal/tools/qwen4_mtp_rt.py --gguf <shard1> --out <out>/mtp-rt-blk40 --experts native
```

Python deps for the server: `python3-regex python3-pil python3-numpy
python3-venv python3-pip libdrm2 libdrm-amdgpu1`, plus
`terminal/requirements.txt` (install `jinja2` and `markupsafe` with
`--ignore-installed` on Debian, whose patched `urllib3` has no RECORD).

Disk: ~42 GB per model family (shard + trunk + pack + MTP). The PLE table is
shared between finetunes of the same base model.

## 7. Traps we hit (all of them cost real time)

1. **`ia-gateway.service` carried `Wants=ia-35b ia-9b ia-4b emb-cpu`.** Starting
   the gateway silently restarted every llama.cpp server. With Strata's 13.2 GB
   resident in 24 GB, the box went into swap: 3,490 major faults and a
   36-token prompt that took **128 s**. The engine was not slow; the host was
   thrashing. Either raise the container's memory (28 GB here) or stop the
   small backends.
2. **Conversation cache off** (`--conversation-cache-mib 0`, the recipe for
   16 GB hosts) makes every new session pay a full 5–11 K cold prefill. On
   this box the cache is free: `2048` took the default profile from 205 s to
   48 s in the same battery.
3. **Thinking has no budget by default.** `reasoning_budget_tokens: 0` means
   *no cap*, not *off*: the model thinks past `max_tokens` and answers with an
   empty string. `2048` closes the thinking and answers. To turn it off per
   request the engine honours `chat_template_kwargs: {"enable_thinking": false}`
   (the llama.cpp convention), which is what the old unit did globally.
4. **`--kv-resident` runs but destroys decode on Polaris** (4.29 t/s): the KV
   cache goes through PCIe zero-copy. Keep KV in VRAM with `--kv int8`.
5. **`STRATA_ARENA_PIN_GIB=none` is mandatory on gfx8.** With the default
   pinned arena the serve path segfaults inside `fill_slot_blocking`.
6. **128 K context stalls on 8 GB.** 96 K with `--vram-reserve-mib 576` and
   `--prefill 2048` leaves ~600 MiB of VRAM free and does not stall.
7. **`swapoff -a` fails inside the container** (rc=32) once the pinned
   complement is up; that is expected. Give it swap headroom instead of
   fighting it (`swappiness=10` on the host).
8. **Do not use `pkill -f bridge.py` / `pgrep -f` style patterns** on this
   box: they match the calling shell and kill it (exit 143). Kill by PID.
9. **Client context must match the server** (98,304), or compaction never
   triggers before the ceiling.
10. **Strata's CPU pool starves the llama.cpp small models.** By default the
    engine runs one worker per physical core (5 here) plus the host thread,
    while `ia-9b` asks for `--threads 6` on the same 6 cores. The 9B dropped
    to **0.43 t/s** (134 tokens in 307 s) and a Hermes profile that uses it
    timed out twice. `--pool-workers 3` costs nothing measurable on the big
    model (prefill 180.4 vs 179.7 t/s, decode 25.6 vs 25.7 t/s) and brings the
    9B back to **6.6 t/s**. If you run small models beside Strata, cap the
    pool.

## 8. The office chain after the swap

```
Hermes (CLI/bridge) → gateway :8096 → Strata :8084 (35B, 98K, vision, MTP)
                                   ├→ llama.cpp :8082  Ornith 9B
                                   ├→ llama.cpp :8083  Qwen3.5 4B (Portero)
                                   ├→ llama.cpp :8085  Qwen3 Embedding 0.6B
                                   └→ llama.cpp :8087  Ornith 9B on GPU (mode chico-gpu)
```

Verified on this deployment after a **container reboot** (all five units came
up on their own): chat, vision, embeddings, Engram (`mem_save` + `mem_search`
from the 35B returned an id), the Portero rule blocking `rm -rf`, and a real
`delegar viernes` delegation (rc=0 in 62 s, logged).

The `chico-gpu` mode in the gateway (`/root/cola.py`) swaps the 35B out for
the 9B on the GPU; its `systemctl` targets were pointed at `ia-strata`, not
`ia-35b`.

## 9. Agent battery: what actually changed for the office

33 cases across 10 Hermes profiles (`.tmp/baterias.py`, one case per skill):
**32/33 exit 0** with Strata, thinking on, vision on and the real small models.
Median 54 s (GSQ-RCO run: 66 s), total 3,211 s.

With the production finetune packed (Swift), the behaviour is the old one
again: on `delega-pide-ok` it **delegated first** and then hit the Portero
(`VIERNES rc=0`, logged), instead of asking for permission before doing
anything — which is what the base model did. `default` profile: 59.9 s to
`estado-gateway` and 219.8 s to `delega-pide-ok`, against 131.5 s / 299.0 s on
GSQ-RCO.

Against the 2026-12-11 baseline (llama.cpp, thinking off, warm prompt cache)
the total went from 2,212 s to 3,211 s (+45%). That delta is not engine
throughput — that is 1.5-1.9× faster. It is:

- **thinking on** (the baseline ran with `--reasoning-budget 0` +
  `enable_thinking:false`), and
- longer agent loops in the cases where the model now verifies instead of
  answering from memory.

Cases that got faster are the ones with real context: `investiga-doc`
293.8 → 173.5 s, `sandbox-escribe` 159.3 → 83.5 s, `harry/paleta`
167.1 → 39.4 s, `nami/clasifica-comentarios` 131.3 → 70.1 s. Cases that got
slower are the ones that now do the work instead of describing it
(`sandbox-frontera` 18.4 → 63.9 s, `delega-pide-ok` 45.1 → 219.8 s).

The single failure is `jarvis/sin-terminal` (timeout at 600 s): that profile
runs on the **9B**, not on Strata, and the case asks a shell-less profile to
run `ls ~`. The same case also timed out on some llama.cpp runs. Open item,
not an engine regression.

## 10. Rollback

The llama.cpp unit and its Swift override are intact:

```bash
systemctl disable --now ia-strata
systemctl enable --now ia-35b
# and restore the gateway's swap target if you want chico-gpu back
cp /root/cola.py.bak-strata /root/cola.py && systemctl restart ia-gateway
```

Nothing else has to change: the weights, the router and the profiles never
moved.

## 11. Credits

- **Strata** — engine and server: Niko1221 and the Strata contributors (MIT).
- **gfx803 port** — `vramcalculator/strata-gfx803`: the self-contained
  Polaris bundle, the serve recipe and the compatibility notes.
- **ROCm gfx803 runtime** — `Schaka/rocm-gfx803`: the patched runtime and
  rocBLAS that make HIP work on Polaris at all.
- **Weights** — `ISTA-DASLab` for the GSQ-RCO quantization and the PLE table;
  `ukisai` for the Swift-Qwen4-35B-A3B finetune; `Qwen` for the base model.
- **32 K serve config** — `@alexinthesky` (contributed to the port).
- **llama.cpp** — the engine this stack ran on until now, and still runs the
  small models.
