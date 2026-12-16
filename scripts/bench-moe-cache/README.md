# bench-moe-cache

> **Superseded (2026-12-16).** The 35B now runs on Strata, not llama.cpp; this
> harness targets the retired llama.cpp path and was never executed. Kept for
> reference only. See `docs/STRATA.md`.

Arnés para decidir si la caché de expertos MoE de llama.cpp mejora a Ornith
35B-A3B en la RX 580. Plan completo: `docs/research/2026-12-06-plan-moe-cache.md`.

**Nada de esto se ejecutó todavía.** El código se escribió y revisó sin hardware
(el servidor estaba apagado el 2026-12-06). La primera corrida real es la que
valida el arnés.

## Orden de ejecución

```bash
# 0. En venator, como root (LXC 103)
systemctl stop llm-35b
/opt/llama.cpp-new/build/bin/llama-server --help | grep -E 'moe-cache|fit-target'
#    si falta --moe-cache-mib, recompilar /opt/llama.cpp-new desde master

# 1. Calibración oficial (6 arranques, pocos minutos)
python3 /opt/llama.cpp-new/scripts/moe-cache-tune.py -- \
    /opt/llama.cpp-new/build/bin/llama-server -m "$MODELO" -cmoe -t 6 -c 32768

# 2. Barrido propio (detiene y restaura llm-35b solo)
scp -r scripts/bench-moe-cache root@venator:/root/
systemd-run --unit=moecache --wait --collect /root/bench-moe-cache/run_sweep.sh

# 3. Calidad, una corrida por configuración (endpoint ya levantado)
python3 quality_battery.py --url http://127.0.0.1:8085 \
    --out docs/evidence/2026-12-06-moe-cache/calidad-base --reps 3
python3 quality_battery.py --url http://127.0.0.1:8085 \
    --out docs/evidence/2026-12-06-moe-cache/calidad-cache --reps 3

# 4. Comparación ciega
python3 compare_quality.py \
    --a docs/evidence/2026-12-06-moe-cache/calidad-base \
    --b docs/evidence/2026-12-06-moe-cache/calidad-cache \
    --out docs/evidence/2026-12-06-moe-cache/informe-calidad.md
```

## Archivos

| Archivo | Qué hace |
|---|---|
| `run_sweep.sh` | Detiene `llm-35b`, arranca `llama-server` en `:8085` por configuración, mide y restaura producción con `trap EXIT` |
| `quality_battery.py` | 6 prompts de perfil Hermes, `temperature 0`, guarda crudos |
| `compare_quality.py` | Etiqueta a ciegas y puntúa lo determinista (exacta, JSON, código) |
| `prompts.json` | Prompts y respuestas esperadas; datos inventados |

## Reglas

- Un solo uso de GPU: el barrido toma `flock` sobre `/run/ia-local.lock`.
- Nunca se toca `/opt/llama.cpp` (build de producción) ni el puerto `:8084` de
  producción.
- Si el script muere, `trap` devuelve `llm-35b`. Igual hay que confirmar
  `:8084` responde al final.
- `--moe-cache-cpu-share` se prueba solo con caché encendida.
- Los números de calidad **no** se leen del informe sin abrir `clave.json`.
