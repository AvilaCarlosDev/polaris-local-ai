# API gateway: one URL, every model, inside and outside the house

The stack is consumed by three agents — **Hermes**, **Pi** and **OpenCode** —
and all three need to reach `venator` from the LAN and from anywhere else.
They do it through a single OpenAI-compatible gateway.

```
             LAN <lan>/24 ─┐
                                ├─► :8096 ia-gateway ─┬─► :8084 qwen4-35b-a3b  (GPU)
   Tailscale 100.64.0.0/10 ────┘                     ├─► :8082 ornith-9b       (CPU)
                                                      ├─► :8087 ornith-9b-gpu  (GPU, on demand)
                                                      ├─► :8083 qwen3.5-4b     (CPU)
                                                      └─► :8085 qwen3-embedding-0.6b
```

Base URL, the same everywhere:

```
http://<gateway-host>:8096/v1
```

`<gateway-host>` is the Tailscale address of the LXC. It works at home too,
because both peers are on the same tailnet.

## Why a gateway and not the servers directly

- The llama-servers only listen on the LAN address, and their ports are
  firewalled to the container. That is deliberate: one door, one key.
- The resident model changes. `qwen4-35b-a3b` and `ornith-9b-gpu` cannot both
  live on the GPU. The gateway owns the switch instead of each client.
- Clients select a backend with the standard `model` field, so nothing custom
  is needed in Hermes, Pi or OpenCode.

## Model catalog

`GET /v1/models` returns the live catalog. Current entries:

| model id | backend | context | notes |
|---|---|---|---|
| `qwen4-35b-a3b` | :8084 | 98304 | workhorse on Strata, vision, native MTP, 20-25 tok/s, 1 slot |
| `ornith-9b` | :8082 | 65536 | CPU, background work, ~7.5 tok/s |
| `ornith-9b-gpu` | :8087 | 65536 | GPU on demand, ~29 tok/s |
| `qwen3.5-4b` | :8083 | 65536 | gatekeeper, ~13 tok/s |
| `qwen3-embedding-0.6b` | :8085 | 8192 | `/v1/embeddings`, 1024 dims |

The reserved mode is reported by `GET /mode`. `POST /swap/grande` and
`POST /swap/chico-gpu` change it explicitly.

## On-demand GPU switching

Two modes:

- **`grande`** (default, boot state): 35B on the GPU, 9B on the CPU, 4B and
  embeddings on the CPU.
- **`chico-gpu`**: 35B and the CPU 9B are stopped; the 9B runs on the GPU.

A request whose `model` needs the other mode triggers the swap and waits for it
(~20 s to go small, ~45 s to come back). A 30 s cooldown after each swap
prevents two clients from thrashing the GPU. During the cooldown the request
gets `409` with the seconds remaining.

Rules:

- A swap waits for in-flight requests to finish (`wait_idle`, 30 s). It never
  cuts a response in half.
- `X-No-Swap: 1` turns the automatic swap off for that request; you get a
  `409` instead.
- `ia-9b-gpu` is not enabled at boot. After a reboot the stack always comes
  back in `grande`. `reconcile()` adopts `chico-gpu` if the unit was left
  running.

## Authentication

One key for the gateway, kept in `/etc/ia-gateway-keys` on the container.
Clients send it as `Authorization: Bearer <key>`; the gateway then injects the
per-backend key, so clients never need to know that the embedding server has a
different one.

`GET /health`, `GET /mode` and `GET /v1/models` are open (metadata only).
Everything else, including `/swap`, requires the key.

## Client configuration

### Hermes — `~/.hermes/config.yaml`

```yaml
model:
  default: qwen4-35b-a3b
  provider: custom:ia-venator
  base_url: http://<gateway-host>:8096/v1
  api_mode: chat_completions
  context_length: 98304
custom_providers:
  - name: ia-venator
    base_url: http://<gateway-host>:8096/v1
    api_key: ${VENATOR_QWEN_API_KEY}
    model: qwen4-35b-a3b
    context_length: 98304
    api_mode: chat_completions
```

Hermes refuses any model whose context window is under **64K**. The 35B is
served at **98,304** (its real Strata window); the CPU backends stay at
65,536, which is all they were sized for. Set `context_length` per model to
the value the backend actually runs, not to the gateway's advertised figure for
the 35B: a client that believes in more window than the engine has will fail
mid-turn instead of compressing early. Switch models with
`hermes chat -m <model id>`; `/model` lists them.

### Pi — `~/.pi/agent/models.json`

```json
{
  "providers": {
    "ia-venator": {
      "baseUrl": "http://<gateway-host>:8096/v1",
      "api": "openai-completions",
      "apiKey": "<gateway key>",
      "models": [
        { "id": "qwen4-35b-a3b", "input": ["text", "image"], "contextWindow": 98304, "maxTokens": 8192,
          "cost": { "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0 } },
        { "id": "ornith-9b", "contextWindow": 65536, "maxTokens": 8192,
          "cost": { "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0 } }
      ]
    }
  }
}
```

Then `/model` inside Pi, or `pi -p --provider ia-venator --model ornith-9b-gpu`.
Pi's `$VAR` interpolation only works when the variable is in the process
environment; a literal key in this file (mode 600) is more reliable.

### OpenCode — `~/.config/opencode/opencode.json`

```json
{
  "provider": {
    "ia-venator": {
      "npm": "@ai-sdk/openai-compatible",
      "options": {
        "apiKey": "<gateway key>",
        "baseURL": "http://<gateway-host>:8096/v1"
      },
      "models": {
        "qwen4-35b-a3b": { "name": "Qwen4 35B-A3B · vision · GPU" }
      }
    }
  }
}
```

Use `opencode run -m ia-venator/qwen4-35b-a3b "..."` or the model picker.

## Memory budget at 64K

The 64K floor costs KV cache. Measured on this box:

| backend | KV type | where | VRAM | decode |
|---|---|---|---|---|
| qwen4 64K | q8_0 | GPU | OOM (needs ~10 GB) | — |
| qwen4 64K | q4_0 | GPU | 7.34 GB | 18.6 tok/s |
| qwen4 64K | q8_0 | RAM (`--no-kv-offload`) | 6.8 GB | 7.8 tok/s |
| ornith-9b 64K | q4_0 | GPU | 6.87 GB | 28.7 tok/s |

KV on the CPU is four times slower on the MoE, so `--no-kv-offload` is a trap
here. Quantize the KV cache to q4_0 and keep it on the GPU.

## Warm-up

`ia-warm35b.timer` runs `/root/warm35b.sh` daily at 07:00. It checks the mode
and, if the 35B is resident, sends a one-token request so page cache and KV are
hot before the first real prompt. It does nothing in `chico-gpu`.

## Operations

```bash
curl -s http://<gateway-host>:8096/mode
curl -s -X POST -H "Authorization: Bearer $KEY" http://<gateway-host>:8096/swap/chico-gpu
curl -s http://<gateway-host>:8096/v1/models
systemctl status ia-gateway ia-35b ia-9b ia-4b emb-cpu
```

Image generation (SD 3.5, :8086) is not part of this catalog: it speaks its own
API, not OpenAI chat.
