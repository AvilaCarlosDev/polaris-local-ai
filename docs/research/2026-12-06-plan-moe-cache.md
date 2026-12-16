# Plan: caché de expertos MoE en la RX 580 (origen: video D_1bgzMWubo)

Fecha: 2026-12-06. Estado: **plan aprobado para ejecutar cuando venator esté
encendido**. Nada de esto se ejecutó todavía: los servidores están apagados.

> **2026-12-16 — superseded, never executed.** The production 35B moved from
> llama.cpp to Strata ([STRATA.md](../STRATA.md)), which replaces the per-token
> expert cache this plan was written to tune. The plan and
> `scripts/bench-moe-cache/` are kept as a record of the harness and the
> quality battery for the retired llama.cpp path; do not run them against the
> current stack.

Objetivo: decidir con números si la *caché de expertos* de llama.cpp
(`--moe-cache-mib` / `--moe-cache-cpu-share`) mejora de verdad a Ornith 35B-A3B
en la RX 580, **sin degradar calidad ni estabilidad**.

---

## 1. Qué tomamos del video y qué no

Verificado contra `ggml-org/llama.cpp` master (`docs/moe-cache.md`,
`common/arg.cpp`): los flags existen y son reales.

| Del video | Lo tomamos | Motivo |
|---|---|---|
| Expertos MoE en RAM (`--n-cpu-moe`) | Ya implementado | Ornith corre con `--n-cpu-moe 32` desde octubre |
| KV cache en 8 bits (`-ctk/-ctv q8_0`) | Ya implementado | `router.py` y unidades de venator |
| `--ubatch-size` grande | Ya implementado | `-ub 2048` medido |
| Hilos ≈ mitad de núcleos | Ya implementado | `--threads 6` de 12 |
| **Caché de expertos (`--moe-cache-mib`)** | **Sí, es la novedad** | Entró en llama.cpp en noviembre; el build de octubre no la tiene |
| **Reparto CPU/GPU de fallos (`--moe-cache-cpu-share`)** | **Sí** | Nuestro PCIe puede ser el cuello de botella; hay que medirlo |
| `--fit*` (auto-ajuste) | Solo como diagnóstico | Preferimos valores medidos y fijos; `--fit` cambia contexto solo |
| `-lm mmap` para leer del SSD | **No** | Con 32 GB el modelo entra en RAM; el SSD da ~1,6 tok/s |
| Números del video (33 tok/s) | **No** | Son RTX 3060 (360 GB/s, CUDA) contra RX 580 (256 GB/s, Vulkan) |

La hipótesis a probar es una sola: **la caché de expertos sube el decode sin
tocar la calidad**. Todo lo demás del video ya está implementado.

---

## 2. Fuentes locales: cuál es la más actualizada

| Fuente | Fecha más reciente | Qué manda en ella |
|---|---|---|
| **Engram** (`project: carlosdev`) | 2026-12-06 | Estado operativo: router `:8090` retirado, actualización del 25-nov, apagón del 5-dic |
| **Sesiones de Claude preservadas** | 2026-12-05 | Detalle técnico más nuevo: Qwen4 probado y descartado, `/opt/llama.cpp-new` compilado, `eval-20261107` borrado |
| **Repo `polaris-local-ai`** | 2026-11-08 (HEAD `711febd`) | Metodología y herramientas de medición |
| `docs/HARDWARE.md` | 2026-11-08 | Hardware y límites físicos |
| Skill `ia-venator` | 2026-12-05 (tabla de modelos del 14-nov) | Reglas de uso y puertos |

Conclusión: **Engram + sesiones de Claude para el estado real; el repo para
cómo medir.** El repo describe un mundo que ya no existe (router `:8090`,
`router.py`, un solo slot). La realidad del 5-dic es LXC 103 con unidades
systemd, `:8084`, 3 slots y Ornith como modelo por defecto.

Tarea obligatoria de la fase 0: **reconciliar el repo con la realidad** antes de
agregar benchmarks nuevos, o los resultados van a quedar en un documento que
describe otra máquina.

---

## 3. Qué nos ha funcionado (y qué no)

### Funcionó
| Decisión | Evidencia |
|---|---|
| Ornith 1.5 35B-A3B AD IQ4_XS como modelo por defecto | 48/50 en la matriz de agentes; 18,8–22,3 tok/s decode, 240 tok/s prefill |
| `--n-cpu-moe` calibrado a mano (30→32) | Tabla VRAM/prefill en `BENCHMARKS.md`; 32 = 6491 MiB, 254 tok/s |
| KV cache `q8_0` + `--cache-reuse 4096` | Medido en las corridas de octubre |
| Matriz de agentes con *graders* ocultos | Detectó que Qwen3.6 escribía en otra carpeta (0/10 real) |
| Unidades systemd con `Restart=on-failure` | Reinicio del 19-nov levantó todo solo |
| Benchmarks como unidad transitoria + lock `ia-local` | Evita pisar el único slot de GPU |

### No funcionó / se retiró
| Cosa | Por qué |
|---|---|
| Router `:8090` + `router.py` | Retirado el 24-nov; la realidad son unidades por modelo |
| LM Studio en paralelo | Duplicaba Ornith y llenaba la VRAM (8119/8192 MiB) |
| Qwen4 35B-A3B | Pre-tokenizer `qwen4` no soportado; 2–3× más lento y verboso |
| Evaluación de Gemma (`eval-20261107`) | Borrada el 5-dic para liberar 20 GB |
| PXA / Kisak-mesa | No aplican al hardware (NVIDIA-only / PPA de Ubuntu) |

---

## 4. Estado que asumimos y lo que hay que verificar

Asumido (con fuente):
- RX 580 2048SP, 8 GB VRAM, `gfx803`, Mesa/Vulkan 1.4; Ryzen 5 5600G; 32 GB DDR4.
- Producción: unidad `llm-35b` en `:8084`, Ornith, 3 slots, contexto 64 K.
- Modelos en `/var/cache/ai/models/` (disco aparte, ~253 GB libres).
- Build de producción `/opt/llama.cpp` del 1-oct (**sin** caché de expertos).

A verificar antes de medir (fase 0, no se puede offline):
1. `llama-server --help` en `/opt/llama.cpp-new` incluye `--moe-cache-mib`.
2. VRAM libre real con `llm-35b` cargado (`nvidia`/`amd` no aplica: usar
   `/sys/class/drm/card*/device/mem_info_vram_used`).
3. Ancho de PCIe **bajo carga** (`lspci -vv` da 2,5 GT/s en reposo; importa el
   valor real porque decide si conviene `--moe-cache-cpu-share`).
4. Cuánto KV cache consume el contexto de 64 K × 3 slots.

---

## 5. Fases

### F0 — Preparación (sin GPU)
1. Snapshot de LXC 103 en Proxmox.
2. Copiar unidades `llm-*` y `/opt/llama.cpp` actual a `/root/backups/2026-12-06-pre-moe-cache/` con checksums.
3. Verificar flags y VRAM libre (puntos 1–4 de arriba).
4. Reconciliar `docs/SETUP.md` y `docs/HARDWARE.md` con LXC 103 / `:8084` / 3 slots.
5. Resolver la rama `fix/router-eval-oom-20261108` y `bench-dsh-night/` (untracked): no perder trabajo, no mezclarlo con esto.

### F1 — Línea base (build actual, `llm-35b` como está)
- `llama-bench`: decode con `-p 512 -n 128` y prefill con `-p 16384`.
- Servidor real: 3 repeticiones de un prompt de ~4 K y otro de ~16 K.
- Guardar crudos en `docs/evidence/2026-12-06-moe-cache/`.

### F2 — Control de regresión (build nuevo, caché apagada)
Mismo build nuevo con `--moe-cache-mib 0`. Separa el efecto "código nuevo de
llama.cpp" del efecto "caché". Sin este paso, cualquier diferencia es
ambigua.

### F3 — Barrido de caché
Con `llm-35b` detenido, unidad transitoria, puerto 8085, `--parallel 1` para
aislar:

| Dimensión | Valores |
|---|---|
| `--moe-cache-mib` | 0, 256, 512, 768, 1024 |
| `--moe-cache-cpu-share` | 0,00 · 0,50 · 0,95 |
| `--n-cpu-moe` | 32 (producción) y 30 (más VRAM para caché) |

No es la matriz completa: se corre primero `scripts/moe-cache-tune.py` oficial
(6 arranques) y después se confirman 3–4 configuraciones a mano. Techo: la
VRAM libre real medida en F0.

### F4 — Batería de calidad (rápida, ciega)
6 prompts de los perfiles reales de Hermes, `temperature 0`, 3 repeticiones:
resumen para cliente, clasificación, extracción a JSON, correo, código y
razonamiento con respuesta verificable (el tren de las 17:00).

Se guardan las salidas **sin etiqueta de configuración**, se mezclan y se
puntúan contra una rúbrica fija. Comparación obligatoria: línea base vs
candidata. Criterio: ninguna regresión.

### F5 — Batería de agentes (lenta, opcional según tiempo)
`scripts/bench-agents/` con Hermes y las 5 tareas de *graders* ocultos
(`semver`, `bugfix`, `extraccion`, `cli`, `refactor`), solo para las 2
configuraciones finalistas. ~70 min por configuración. Es la misma batería que
eligió a Ornith; no se reemplaza por la rápida.

### F6 — Estabilidad
- 30 min de soak con 3 slots concurrentes.
- Vigilar VRAM, RSS, OOM del kernel y `journalctl -u`.
- Reiniciar el servicio y comprobar que vuelve solo.

### F7 — Decisión y cierre
- Si pasa: `drop-in` de systemd con los flags ganadores, medición post-cambio,
  `BENCHMARKS.md` + `README` + `MODELS.md` actualizados (regla del repo).
- Si no pasa: rollback y registrar el resultado negativo en `BENCHMARKS.md`.
  Un "no mejoró" documentado también es un resultado.

---

## 6. Criterios de adopción (números, no opiniones)

| Métrica | Umbral |
|---|---|
| Decode (4 K y 16 K) | ≥ +10 % en al menos uno, sin empeorar el otro > 3 % |
| Prefill (16 K) | No empeorar > 5 % |
| Calidad F4 | 0 regresiones; el caso de razonamiento debe seguir correcto |
| Calidad F5 | Puntaje ≥ línea base en las 5 tareas |
| Estabilidad | 0 OOM, 0 reinicios, VRAM bajo el techo medido |
| Repetibilidad | La mejora se mantiene en 3 corridas |

Si mejora la velocidad pero falla calidad o estabilidad: **se descarta**.

---

## 7. Riesgos

| Riesgo | Mitigación |
|---|---|
| El build nuevo cambia otras cosas | F2 como control con caché en 0 |
| `--moe-cache-*` no funciona en Vulkan | Se detecta en F3; si falla, se documenta y se cierra |
| Caché que empeora (caso reportado 17,75 → 14,23 tok/s) | Barrido acotado y criterio de adopción |
| VRAM insuficiente con 64 K × 3 slots | Bajar caché o `--n-cpu-moe 30`; nunca tocar producción sin medir |
| Quedarse sin el servidor | Unidades transitorias + restauración verificada al final de cada corrida |
| Perder trabajo previo del repo | F0.5 antes de cualquier commit |

## 8. Rollback

`systemctl stop llm-35b-test && systemctl start llm-35b`, verificar `:8084` con
`/v1/models`, y restaurar la unidad desde el backup de F0 si el drop-in queda
mal. El build viejo queda intacto en `/opt/llama.cpp`.

## 9. Fuera de alcance

- Modelos nuevos (Qwen4 sigue bloqueado por tokenizer).
- `--fit*` como sustituto de valores medidos.
- Cambios de cuantización o de modelo por defecto.
- Cualquier prueba que use el slot de GPU sin lock.
