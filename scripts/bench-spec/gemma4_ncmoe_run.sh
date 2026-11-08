#!/bin/bash
# Gemma 4 26B-A4B: ajuste de --n-cpu-moe con -c 65536 y mmproj. Corre en el host venator.
# El servidor de prueba es polaris-eval-*: si llega una petición real, el router lo para.
set -u
OUT=/root/gemma-ncmoe-$(date +%Y%m%d-%H%M).txt
D=/var/cache/ai/models/eval-20261107
UNIT=polaris-eval-gemma-bench
avail(){ awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; }
gpu(){ pct exec 103 -- sh -c 'echo $(( $(cat /sys/class/drm/card0/device/mem_info_vram_used)/1048576 ))MiB gtt=$(( $(cat /sys/class/drm/card0/device/mem_info_gtt_used)/1048576 ))MiB'; }
log(){ echo "$*" | tee -a "$OUT"; }
log "INICIO $(date +%T) avail=$(avail)MiB gpu=$(gpu)"
pct exec 103 -- systemctl stop llama-server; sleep 3
log "sin llama-server: avail=$(avail)MiB gpu=$(gpu)"
for n in 30 24 20 18 16; do
  pct exec 103 -- systemd-run -q --unit=$UNIT /opt/llama.cpp/build/bin/llama-server \
    -m $D/gemma4-26b.gguf --mmproj $D/gemma4-mmproj.gguf --host 127.0.0.1 --port 8086 \
    -ngl 99 --n-cpu-moe $n -ub 512 -c 65536 --parallel 1 --threads 6 \
    --cache-type-k q8_0 --cache-type-v q8_0 -fa on --jinja
  ok=0; min=$(avail); t0=$(date +%s)
  for i in $(seq 1 240); do
    a=$(avail); [ "$a" -lt "$min" ] && min=$a
    if [ "$a" -lt 2500 ]; then log "ABORTA n=$n: MemAvailable $a MiB"; pct exec 103 -- systemctl stop $UNIT; break 2; fi
    pct exec 103 -- curl -sf http://127.0.0.1:8086/health >/dev/null && { ok=1; break; }
    pct exec 103 -- systemctl is-active -q $UNIT || break
    sleep 1
  done
  if [ $ok = 1 ]; then
    carga=$(( $(date +%s)-t0 )); g=$(gpu)
    pct exec 103 -- python3 -I /root/gemma4_prompt.py 8086 > /tmp/gemma-r.txt 2>&1 & p=$!
    while kill -0 $p 2>/dev/null; do
      a=$(avail); [ "$a" -lt "$min" ] && min=$a
      if [ "$a" -lt 2500 ]; then log "ABORTA n=$n en prompt: MemAvailable $a MiB"; pct exec 103 -- systemctl stop $UNIT; break 2; fi
      sleep 1
    done
    log "ncmoe=$n VRAM=$g carga=${carga}s minAvail=${min}MiB $(tail -1 /tmp/gemma-r.txt)"
    log "   $(pct exec 103 -- journalctl -u $UNIT --no-pager | grep -E 'offloaded|model buffer size' | sed 's/.*\] //' | tr '\n' ';')"
  else
    log "ncmoe=$n NO ARRANCÓ: $(pct exec 103 -- journalctl -u $UNIT -n 4 --no-pager | tail -3 | tr '\n' ';')"
  fi
  pct exec 103 -- systemctl stop $UNIT; pct exec 103 -- systemctl reset-failed $UNIT 2>/dev/null; sleep 3
done
pct exec 103 -- systemctl start llama-server
log "FIN $(date +%T) RESTAURADO avail=$(avail)MiB"
