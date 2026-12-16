#!/bin/bash
# Barrido de cache de expertos MoE para Ornith 35B-A3B en la RX 580.
#
# Corre EN venator (root, LXC 103) como unidad transitoria:
#   scp -r scripts/bench-moe-cache root@venator:/root/
#   systemd-run --unit=moecache --wait --collect /root/bench-moe-cache/run_sweep.sh
#
# Detiene llm-35b durante la prueba y lo devuelve al terminar, pase lo que pase.
# Nunca usa el puerto de produccion ni toca /opt/llama.cpp.
set -uo pipefail

LLAMA=${LLAMA:-/opt/llama.cpp-new/build/bin}
PUERTO=${PUERTO:-8085}
CTX=${CTX:-65536}
HILOS=${HILOS:-6}
UB=${UB:-2048}
OUT=${OUT:-/root/moe-cache-bench/salida}
SERVICIO=${SERVICIO:-llm-35b}
CLAVE=${CLAVE:-$(cat /etc/ia/api-key 2>/dev/null || true)}
NCMOES=${NCMOES:-"32 30"}
CACHES=${CACHES:-"0 256 512 768 1024"}
SHARES=${SHARES:-"0 0.5 0.95"}

mkdir -p "$OUT"
RES="$OUT/velocidad.jsonl"; : > "$RES"

if [ ! -x "$LLAMA/llama-server" ]; then echo "no existe $LLAMA/llama-server"; exit 2; fi
if ! "$LLAMA/llama-server" --help 2>&1 | grep -q -- '--moe-cache-mib'; then
  echo "este build no tiene --moe-cache-mib"; exit 2
fi

MODELO=${MODELO:-$(ls /var/cache/ai/models/*ornith*35b*.gguf 2>/dev/null | head -1)}
if [ -z "${MODELO:-}" ] || [ ! -f "$MODELO" ]; then echo "define MODELO=/ruta/al.gguf"; exit 2; fi

exec 9>/run/ia-local.lock; flock -w 600 9 || { echo "IA local ocupada"; exit 3; }

restaurar() {
  [ -n "${PID:-}" ] && kill "$PID" 2>/dev/null
  sleep 2
  systemctl start "$SERVICIO"
  for _ in $(seq 1 30); do
    curl -sf -H "Authorization: Bearer $CLAVE" "http://127.0.0.1:8084/v1/models" >/dev/null && break
    sleep 2
  done
  curl -sf -H "Authorization: Bearer $CLAVE" "http://127.0.0.1:8084/v1/models" >/dev/null \
    && echo "RESTAURADO: $SERVICIO responde en :8084" \
    || echo "ATENCION: $SERVICIO no responde, revisar a mano"
}
trap restaurar EXIT

systemctl stop "$SERVICIO"; sleep 2

# Prompts sinteticos (sin datos reales): 4 K y 16 K tokens aproximados.
python3 - "$OUT" <<'PY'
import pathlib, sys
d = pathlib.Path(sys.argv[1])
palabra = "contexto de prueba para medir velocidad de lectura en llama.cpp "
for n, tok in (("corto", 4000), ("largo", 16000)):
    (d / f"prompt-{n}.txt").write_text((palabra * (tok // 8)) + "\nResume en una linea.", encoding="utf-8")
PY

pedir() { # $1=archivo  $2=etiqueta  (imprime fila json)
  local s e r
  s=$(date +%s)
  r=$(python3 - "$PUERTO" "$CLAVE" "$1" "${MODELO_API:-local}" <<'PY'
import json, sys, urllib.request
puerto, clave, ruta, modelo = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
texto = open(ruta, encoding="utf-8").read()
cuerpo = {"model": modelo, "messages": [{"role": "user", "content": texto}],
          "temperature": 0, "max_tokens": 128, "stream": False}
req = urllib.request.Request(f"http://127.0.0.1:{puerto}/v1/chat/completions",
    data=json.dumps(cuerpo).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {clave}"})
try:
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read()); print(json.dumps(d.get("usage", {})))
except Exception as e:
    print(json.dumps({"error": str(e)[:200]}))
PY
)
  e=$(date +%s)
  echo "{\"cfg\":\"$CFG\",\"ncmoe\":$NCMOE,\"cache\":$CACHE,\"share\":$SHARE,\"prompt\":\"$2\",\"s\":$((e-s)),\"uso\":$r}" | tee -a "$RES"
}

for NCMOE in $NCMOES; do
  for CACHE in $CACHES; do
    for SHARE in $SHARES; do
      # share solo tiene sentido con cache encendida
      [ "$CACHE" = "0" ] && [ "$SHARE" != "0" ] && continue
      CFG="ncmoe$NCMOE-cache$CACHE-share$SHARE"
      LOGF="$OUT/server-$CFG.log"
      "$LLAMA/llama-server" -m "$MODELO" --host 127.0.0.1 --port "$PUERTO" \
        -ngl 99 --n-cpu-moe "$NCMOE" -c "$CTX" --parallel 1 --threads "$HILOS" \
        -ub "$UB" --cache-type-k q8_0 --cache-type-v q8_0 -fa on --jinja \
        --api-key "$CLAVE" --reasoning-budget 0 \
        --moe-cache-mib "$CACHE" --moe-cache-cpu-share "$SHARE" \
        > "$LOGF" 2>&1 &
      PID=$!
      ok=0
      for _ in $(seq 1 120); do
        curl -sf -H "Authorization: Bearer $CLAVE" "http://127.0.0.1:$PUERTO/health" >/dev/null && { ok=1; break; }
        kill -0 "$PID" 2>/dev/null || break
        sleep 2
      done
      if [ $ok -ne 1 ]; then
        echo "{\"cfg\":\"$CFG\",\"error\":\"no arranco\"}" | tee -a "$RES"
        kill "$PID" 2>/dev/null; unset PID; continue
      fi
      MODELO_API=$(python3 - "$PUERTO" "$CLAVE" <<'PY'
import json, sys, urllib.request
puerto, clave = sys.argv[1], sys.argv[2]
req = urllib.request.Request(f"http://127.0.0.1:{puerto}/v1/models",
    headers={"Authorization": f"Bearer {clave}"})
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        datos = json.loads(r.read()).get("data", [])
    print(datos[0]["id"] if datos else "local")
except Exception:
    print("local")
PY
)
      pedir "$OUT/prompt-corto.txt" calentamiento
      pedir "$OUT/prompt-corto.txt" corto
      pedir "$OUT/prompt-largo.txt" largo
      grep -E 'MiB|moe|cache' "$LOGF" | grep -iE 'vram|device|compute|buffer' | head -5 > "$OUT/memoria-$CFG.txt"
      kill "$PID" 2>/dev/null; wait "$PID" 2>/dev/null; unset PID
      sleep 3
    done
  done
done

echo "listo: $RES"
