# Using it as an agent engine

The stack exposes a standard OpenAI-compatible API, so anything that speaks
that protocol can use it. The setup below is the one actually running: **Hermes
Agent** driving every model in this repository as its reasoning engine, with
its own memory served over MCP.

## 1. Point the agent at the gateway

`~/.hermes/config.yaml`:

```yaml
model:
  default: qwen4-35b-a3b
  provider: custom:ia-venator
  base_url: http://<gateway-host>:8096/v1   # ia-gateway, LAN and Tailscale
  api_mode: chat_completions
  context_length: 98304
```

`provider: custom:<name>` is what makes the agent use your endpoint instead of
a cloud provider. Hermes enforces a **64K minimum** context window. The 35B is
declared at **98,304** (the real Strata window) and the CPU backends at
65,536, which is all they run. `context_length` must match the backend, not a
copy-pasted default: over-declaring it makes Hermes skip compressions it needs.
The full model catalog, the on-demand GPU switch and the per-client setup live
in [GATEWAY.md](GATEWAY.md).

## 2. Keep the key out of the config

`api_key: ${VENATOR_QWEN_API_KEY}` expands from the environment, so the real
value lives in `~/.hermes/.env` — never in `config.yaml`, which is the file most
likely to be copied, diffed or committed:

```bash
echo 'VENATOR_QWEN_API_KEY=the-key-from-/etc/ia-gateway-keys' >> ~/.hermes/.env
chmod 600 ~/.hermes/.env
```

The gateway accepts one key and injects the per-backend key itself, so the
agent never needs the embedding server's separate key.

## 3. Give the agent memory over MCP

An agent that cannot remember yesterday is a demo, not a tool. Memory is
[Engram](https://github.com/Gentleman-Programming/engram), run **on the
machine where the agent runs**, as a local MCP server over stdio:

```yaml
mcp_servers:
  engram:
    command: env
    args:
      - ENGRAM_DATA_DIR=/home/you/.local/share/engram/data
      - /home/you/.local/bin/engram
      - mcp
      - --tools=agent
    enabled: true
```

It used to run on the CT and be reached over SSH. Local is better on every
axis that matters here: no network hop on every memory call, it keeps working
when the GPU box is off, and the memories stay on the disk of the machine you
work on. Moving it is a copy of `engram.db`; compare the observation titles in
both databases before deleting the old one.

`systemd/optional/engram-proxy.service` is still in the repo for a setup that
wants Engram on the server and shared over the LAN; `setup.sh` does not
install it.

Verify it registered:

```bash
hermes mcp list
# Name      Transport                      Tools   Status
# engram    env ENGRAM_DATA_DIR=/home...   all     ✓ enabled
```

## 4. Give it a voice

`~/.hermes/SOUL.md` holds the persona — how it answers, how long replies
should be, what it must never do. Keep it separate from `config.yaml` so
changing tone never risks breaking configuration.

## 5. Confirm the whole chain

Ask something that requires *both* the local model and a tool call:

```bash
hermes chat -q "¿Qué IP tiene la LXC ia? Úsala de la herramienta de memoria."
```

A correct answer means the agent selected your model, reached the endpoint,
invoked the MCP tool and composed a reply — the full loop, with no cloud
involved.

## Keep a stalled request from hanging

Two settings in `~/.hermes/config.yaml` bound what a slow or wedged server can
do to the agent. They live next to the provider definition:

```yaml
providers:
  venator:
    api: http://<router-host>:8090/v1   # your router, via Tailscale
    api_key: ${IA_API_KEY}
    transport: openai_chat
    request_timeout_seconds: 900       # hard ceiling for the whole request
    stale_timeout_seconds: 300         # give up on a stream that stopped emitting

fallback_providers: []                 # no cloud failover
```

Why these values, on this stack:

- **The ceiling must cover a full prefill.** The first message of a session
  arrives with ~20 K tokens; at ~130 tok/s that is ~150 s before the first
  token appears. 900 s absorbs a cold prefill plus a long reasoning reply and
  still stops a genuinely stuck connection.
- **`stale_timeout_seconds` is the anti-hang.** The stream is what keeps a
  turn alive; if it stops emitting, 300 s is enough for any real gap between
  tokens and short enough that you are not left staring at a frozen prompt.
- **Keep cloud failover off.** With `fallback_providers: []` a local failure
  surfaces as an error you can see. A paid-out cloud key turns the same
  failure into a request that leaves the machine, stalls on the provider's
  side and looks like a hang — the failure mode this stack is meant to avoid.

Measured behaviour with these values (same day, one slot):

| Turn | Input tokens | Cache read | Wall |
|---|---:|---:|---:|
| First message of a session | 19,927 | 0 | 138.65 s |
| Next message, same session | 4 | 19,923 | 16.86 s |

The slot is shared with any other local client (OpenCode); if another client
prefills in between, your next turn pays the cold column again. That is
occupancy, not a hang — the timeouts above never trigger for it, because the
server keeps streaming. Diagnosis and the raw server-side line are in
[LOCAL-STABILITY.md](LOCAL-STABILITY.md#slot-contention-2026-10-23).

## Switching engines mid-conversation

Because the router serves every model behind one URL, changing the agent's
model is a one-line edit — or, for an ad-hoc run:

```bash
hermes chat -m ornith-1.5-35b-a3b-ad-iq4_xs -q "your hard question"
```

Expect a swap pause on the first request to a model that is not already
loaded; see [BENCHMARKS.md](BENCHMARKS.md).

## What to expect on screen

Real measurements from this machine. Worth knowing before you conclude
something is broken:

| | Wall time |
|---|---:|
| First message of a session (cold model) | **~161 s** |
| First message of a session (model already loaded) | **~130 s** |
| Any later message in the same session | **~21–25 s** |
| `hermes doctor`, no model call at all | **11.7 s** |

Three separate costs stack up:

1. **A ~20,100-token prompt.** Hermes sends ~55 KB of identity plus 27 tool
   schemas on every call. At ~160 tok/s that is ~124 s of prefill the model
   pays before it reads your sentence. llama.cpp's KV cache collapses this to
   **25–71 tokens** on turns 2+, so the two-minute cost is paid **once per
   session** — not per message.
2. **CLI relaunch per invocation.** `hermes chat` is a fresh process each time:
   boot, MCP spawn, session write. That is the ~11.7 s floor visible even when
   the model answers in under 4 s.
3. **Model swaps**, 7–35 s, only when the requested model is not loaded.

A consequence worth acting on: **the fast model in [BENCHMARKS.md](BENCHMARKS.md)
will not feel fast inside the agent.** `qwen2.5-coder-1.5b` generates at 96
tok/s, but through Hermes the floor is set by prompt and CLI overhead, not by
decode speed. For interactive use, favour models that stay loaded.

Full breakdown with per-turn prefill/decode numbers:
[BENCHMARKS.md → Latency through an agent](BENCHMARKS.md#latency-through-an-agent-what-you-actually-feel).

## Context compression on a 96K local model

Long sessions eventually hit Hermes' context compression: it asks the model
for a summary of the middle of the conversation and replaces it. On this
stack that used to stall for 300 s and give up — five times in one evening,
25 minutes of dead waiting. The router-side causes and their fixes are in
[TROUBLESHOOTING.md](TROUBLESHOOTING.md#the-agent-stalls-for-300-s-while-compressing-context).
The Hermes side is one setting:

```yaml
compression:
  threshold_tokens: 60000   # the cap Hermes actually honours
  protect_last_n: 8         # a shorter verbatim tail frees more per compaction
  protect_first_n: 3
```

**`threshold` alone does nothing here.** Hermes raises any `threshold` below
75% to 75% for windows under 512K tokens, then caps the result at 85%. With
the 96K window the 75% floor is **73,728 tokens**: by then a summary costs
more than 9 minutes of prefill and decode has dropped well below short-context
speed. `threshold_tokens` is an absolute cap that bypasses that floor, and
60,000 is the value measured here (see *What a compression costs* below).

**Do not set it too low either.** After a compaction Hermes keeps its base
prompt (identity plus tool schemas), the protected tail and the summary. On
this build the base prompt of a first turn is **14,911–16,406 tokens** (tool
schemas included), the tail depends on `protect_last_n`, and the summaries
measured here run 3.5–4.7K tokens. That floors the post-compaction request
around **20–24K**. A threshold below that can never be satisfied and fires on
every turn; 60,000 leaves room for a real conversation between compressions.

**The first turn is not compressed.** A session that opens with one huge
message (a pasted log, a whole document) is sent as-is: with only three
messages on record, `protect_first_n: 3` protects the whole conversation, the
compressor reports *"Compression made no progress"* in 27 ms and the request
goes out at full size. Measured: a 79,753-token first message took **583 s**
(9 m 43 s) and returned normally — under the 96K window it completes, it just
pays the whole prefill. Compressing that first turn would need
`protect_first_n: 1` and is not what this stack configures.

**What a compression costs here (measured 2026-12-16).** A real multi-turn
session crossed the gate at 61,063 estimated tokens: the auxiliary summary call
took **239.4 s**, total compression 241.1 s, reclaiming 28,776 tokens and
leaving the next request at 21,775 tokens (answered in 48.1 s). The whole turn,
compression included, was **289.7 s**. A turn where the protected tail still
covered the only large message was skipped in 27 ms with no progress; the next
turn compacted normally. Raw log:
[`evidence/2026-12-16-hermes-compression.log`](evidence/2026-12-16-hermes-compression.log)
and the scaling tables in [BENCHMARKS.md](BENCHMARKS.md#96k-on-strata-and-the-same-work-through-hermes--2026-12-16).
The cost is the summariser's own output, not the re-read: its prompt was 3,702
tokens and still took 239 s.

**Limit the summary's reasoning, do not switch it off.** Ornith thinks
before it writes. Hermes sends the summary without `max_tokens` on purpose and
throws away any reply that ends in `finish_reason=length`, so the output must
never be capped below a full summary (the router's default is 16384 for that
reason). What can be bounded is the thinking:

```yaml
auxiliary:
  compression:
    extra_body:
      reasoning_budget_tokens: 1024
```

Measured on a 26,546-token summary prompt with `scripts/bench-summary.py`
(n=2 per mode; raw rows in
[`evidence/2026-10-08-summary-reasoning.jsonl`](evidence/2026-10-08-summary-reasoning.jsonl)):

| Reasoning | Wall | Output tokens | Summary |
|---|---:|---:|---|
| unbounded (default) | 328 – 856 s | 4,247 – 8,488 | detailed, correct |
| `reasoning_budget_tokens: 2048` | 284 – 362 s | 3,684 – 4,661 | detailed, correct |
| **`reasoning_budget_tokens: 1024`** | **197 – 266 s** | 2,592 – 3,456 | **detailed, correct** |
| `enable_thinking: false` | 46 – 100 s | 617 – 1,332 | uneven: one run summarised its own instructions |

The 856 s run includes reading the prompt cold (168 s); the others reuse it.
Thinking off is the fastest, but one of its two summaries kept almost nothing
of the conversation, and a bad summary is worse than a slow one: Hermes
replaces the middle of the session with it.

**End to end, with both fixes** (router cap 16384, reasoning budget 1024),
15 Hermes turns of ~2K tokens each: compression fired at 39,530 tokens, the
summary call went out at 17:36:47 and was committed at 17:40:54 — **4 min 7 s,
complete, no stall** (13 → 9 messages). Timeline:
[`evidence/2026-10-08-hermes-compression-e2e.log`](evidence/2026-10-08-hermes-compression-e2e.log).

**Leave headroom above the post-compaction floor.** Hermes keeps a verbatim
tail of at least ~10K tokens on top of its ~21K fixed prompt, so a compaction
here lands at ~34–36K. With turns as large as the test's, the first attempt had
nothing worth summarising (refused: the summary would have grown the
transcript) and the second only went from ~37.6K to ~35.6K. Two weak
compactions latch Hermes' anti-thrash breaker and automatic compression stops
for that session. A real session with many small messages (2026-10-07:
115 → 37 messages) does not hit it; if yours does, raise `threshold_tokens`
rather than lowering the tail.

**The next turn re-reads the summary and the tail.** At each compaction
Hermes rebuilds its system prompt and swaps the middle of the conversation for
the summary, so the turn after it re-reads from there — 19,976 of 39,283
tokens were reused in the run above. Expect one slow turn (~1–2 min) after
each compaction; the router keeps the conversation cached across the summary
call itself (`scripts/repro-agent-stall.py --only agent`: 104 tokens re-read
after a side request on a 34K-token conversation).

## Other consumers

Anything OpenAI-compatible works unchanged:

- **opencode** — add a `provider` with `baseURL` set to the router
- **Ollama/Cline/LiteLLM-style clients** — same, via their custom-endpoint option
- **Anything with `OPENAI_BASE_URL`** — export it and go:

```bash
export OPENAI_BASE_URL=http://<router-host>:8090/v1
export OPENAI_API_KEY="$IA_API_KEY"
```

## What this buys you

- No tokens billed, no request limits, no data leaving the machine.
- The agent can be given a *big* model for hard steps and a *fast* one for
  routine steps without changing a line of agent code.
- The memory layer is on your disk too — the whole stack is yours.
