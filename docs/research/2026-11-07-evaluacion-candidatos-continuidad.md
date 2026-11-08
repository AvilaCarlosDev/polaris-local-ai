# Continuidad de evaluación — Qwen3.5-9B y Gemma 4 26B-A4B

Actualizado: 2026-11-07, sesión con Carlos. Leer completo antes de continuar.
Carlos cambia de Astra a Luna y pide seguir fielmente estos pasos. NO reiniciar el trabajo.
ESTADO: descarga en curso; ningún candidato evaluado, ningún resultado nuevo aún.

## Objetivo y autorización

Carlos autorizó descargar, configurar según SUS guías de Polaris y evaluar:
1. unsloth/Qwen3.5-9B-GGUF, Q4_K_M + proyector F16.
2. unsloth/gemma-4-26B-A4B-it-GGUF, UD-IQ4_XS + proyector F16.

Quiere compararlos con sus resultados anteriores (especialmente Ornith 1.5 9B y 35B)
para código, refactorización, demos, tareas generales, visión, tools y respuestas
de WhatsApp para Parrotflow. Dos slots son deseables si son eficientes.
Carlos afirma que el Qwen3.6 grande YA falló su prueba de dos slots: NO insistir
en volver a optimizarlo como propuesta principal. Buscar alternativas.

## Reglas de ejecución

- Un solo modelo/agente local en uso a la vez. Leer skill ia-local; usar su
  estado y su candado. Delegaciones normales: ia-local.sh delegar.
- Para la matriz agéntica, el README del benchmark exige mantener
  $XDG_RUNTIME_DIR/ia-local.lock (o /tmp/ia-local.lock) durante TODO el run.
  No lanzar agentes concurrentes. Dos solicitudes simultáneas únicamente en
  la prueba explícita y controlada de dos slots, autorizada por Carlos; no
  convertir esto en un cambio permanente ni en delegaciones paralelas.
- Solo datos ficticios. No enviar WhatsApp reales ni consultar datos privados.
- Herramientas en entorno aislado y usuario limitado, nunca reabrir el agente
  web como root. No tocar proyectos reales para comprobar código generado.
- No desactivar reglas ni dar acceso a secretos a modelos. Los graders ejecutan
  código generado: también deben ir aislados.
- Mantener los modelos actuales y configuración de OpenCode/Gentle AI/Engram.
  No actualizar OpenCode a latest: usar el binario 2.1.2 instalado.
- No reemplazar valores predeterminados hasta tener evidencia.
- Antes de parar servicios, verificar usuarios activos, guardar estado y preparar
  restauración. Al terminar restaurar router/llama-server y cerrar túneles.
- No asumir velocidades, calidad o dos slots basándose en parámetros o tamaño.
- Informar progreso cada ~60 s. No finalizar dejando la evaluación prometida sin
  ejecutar salvo bloqueo real. Ante cambio de modelo de Codex, retomar aquí.

## Infraestructura verificada

Repositorio: /home/user/Projects/polaris-local-ai
Parrotflow: /home/user/Projects/parrotflow-anker-base
SSH directo CT: ssh -o BatchMode=yes mcp (root, 192.0.2.10).
Host: ssh venator-ts (Tailscale 192.0.2.10); pct exec 103.
5600G, 32 GB físicos, CT con 24 GiB RAM, RX580 2048SP 8 GB, Vulkan RADV.
Motor /opt/llama.cpp/build/bin/llama-server, commit 0c1e570.
Su fuente reconoce qwen35, qwen35moe y gemma4.
Admite --mmproj, --n-cpu-moe, --parallel, --reasoning-budget.
Esto NO prueba que el GGUF nuevo cargue ni que visión funcione.
Disco raíz: ~35 GB libres. /var/cache/ai es OTRO disco con ~162 GB libres
antes de la descarga: almacenar candidatos allí.
Servicios router y llama-server activos al iniciar; Qwen3.6 cargado; slot libre.
No se han parado ni modificado para esta evaluación.
Router serializa peticiones mediante _load_lock durante ensure + forward.
Cambiar solo --parallel a 2 NO habilita concurrencia a través del router.
Para evaluar dos slots usar endpoint aislado y confirmar concurrencia real.

## Descarga en curso — retomar, no duplicar

exec session_id: 84046. Usar write_stdin con chars vacíos para leer estado.
Si la sesión ya no existe, comprobar procesos y archivos por SSH.
Comando remoto usa flock -n /run/polaris-eval-download.lock.
Descarga secuencial con curl -fL --retry 3 -sS -C -, verifica SHA256 completo,
y solo al terminar los cuatro archivos escribe manifest.json.
Directorio: /var/cache/ai/models/eval-20261107
Última observación: qwen35-9b.gguf ~3.3 GB, todavía parcial. No cargarlo antes
de completar y verificar hash. No imprimir secretos.

Archivos fijados:
- repo unsloth/Qwen3.5-9B-GGUF, revisión 3885219b6810b007914f3a7950a8d1b469d598a5
  Qwen3.5-9B-Q4_K_M.gguf -> qwen35-9b.gguf
  bytes 5680522464
  SHA256 03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8
  mmproj-F16.gguf -> qwen35-mmproj.gguf
  bytes 918166080
  SHA256 f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f
- repo unsloth/gemma-4-26B-A4B-it-GGUF, revisión c099eb48e663fd284577b04978a94ffccb261841
  gemma-4-26B-A4B-it-UD-IQ4_XS.gguf -> gemma4-26b.gguf
  bytes 13597177568
  SHA256 babd1e389d386352f71600765d37390f7dc993fbfad6725caccf996ffe34aecf
  mmproj-F16.gguf -> gemma4-mmproj.gguf
  bytes 1193058784
  SHA256 418a6d8723067cd712235facbbc5cba6c8fbbd413fc1292d2aace5a027d5a42f
URL: https://huggingface.co/{repo}/resolve/{revision}/{nombre_original}
Total ~21.39 GB decimales. Descarga autorizada, solicitud anterior aprobada.

## Referencias obligatorias antes de configurar

Leer docs/HARDWARE.md, MODELS.md, BENCHMARKS.md (especialmente desde línea 313),
LOCAL-STABILITY.md y docs/research/2026-10-26-codex-mejoras-ia-local.md.
Leer router.py MODEL_ARGS. Algunas advertencias antiguas contra -ngl 99 están
desactualizadas: -ngl 99 CON --n-cpu-moe fue la optimización posterior.
No copiar los números de capas de Qwen a Gemma sin comprobar arquitectura.
El rendimiento depende de prefill, decode, razonamiento, caché y prompts.
No sumar VRAM y RAM como si fueran un bloque idéntico.

Qwen3.6 medido: 16.5 GiB pesos, --n-cpu-moe 30, -ub 2048, -c 65536,
--parallel 1, --threads 6, KV q8_0. 7221 MiB VRAM, ~240 pp/s, ~18.8 tg/s.
ncmoe32:6491MiB/254.2pp; ncmoe40:3482MiB/236.1pp. NO extrapolar decode.
ngram-mod: edición ~27.4tg/s, código nuevo no mejora.
Ornith35 razona; Qwen3.6 actual tiene reasoning-budget 0.
Estos datos de memoria orientan el balance; no justifican reintentar dos slots
en el modelo ya descartado.

## Baselines reales ya leídos

docs/evidence/2026-10-26-matrix-opencode2.jsonl:
OpenCode 2.1.2, cinco tareas semver/bugfix/extraccion/cli/refactor:
Ornith35: 10/10,7/7,10/10,6/7,6/6 =39/40; tiempos 329,253,112,342,512 =1548s.
Qwen3.6+ngram:10/10,6/7,10/10,6/7,6/6=38/40;
tiempos 517,351,78,211,409=1566s.
Hermes Ornith35 39/40,1021s en 2026-10-26-matrix-ornith35-hermes.jsonl.
Ornith9B Hermes 37/40,892s en docs/evidence/2026-10-25-matrix-r2-r4.jsonl.
También existe 2026-10-25-matrix-r1-r4-all.json: NO sumar R1 y R2 semver
como si fueran tareas distintas ni elegir el mejor resultado a posteriori.
Una repetición por celda: una diferencia de 1 punto no prueba superioridad.

La prueba web manual del mismo día NO es el benchmark de 40 puntos:
Ornith35 hizo una batería básica, luego se atascó >23000 tokens, produjo
palabras Python en español (en/como), ignoró no borrar/no salir de carpeta.
Fue restaurado el servicio normal y borrada /root/polaris-prueba a pedido.
Usar ese antecedente para evaluar honestidad, límites y loops, no como
una puntuación comparable a los graders de octubre.

## Runner existente y precauciones

scripts/bench-agents/README.md, tareas.py, fixtures/, graders/, rondas.sh.
Enunciados congelados: semver, bugfix (tests intocables SHA), extraccion
(correo ficticio), cli (notas), refactor (mismo resultado).
Grader oculto: 10+7+10+7+6 =40 puntos.
rondas.sh admite MODELOS/CLIENTES/OUT; limita 900s/tarea, usa
opencode run --standalone --agent gentleman -m ia-local/MODEL --auto.
NO lanzarlo a ciegas: --auto y grader ejecutan código, hay que aislarlos;
usa configuración habitual y puede tocar memoria/MCP. Preparar copia controlada
con reglas y aislamiento, registrar diferencias frente al baseline.
No mostrar graders al modelo. Mantener enunciados y versiones iguales.

La orden normal opencode es wrapper:
~/.local/bin/opencode ejecuta mise use -g opencode (puede intentar instalar latest).
Evitar wrapper. Binario instalado:
 /home/user/.local/share/mise/installs/opencode/2.1.2/node_modules/.mise/@opencode+cli-linux-x64@2.1.2/node_modules/@opencode/cli-linux-x64/bin/opencode
Al ejecutar --help dentro de sandbox read-only falla porque escribe logs.
Usar escalación para ejecución autorizada o entorno aislado escribible.
Existe /usr/bin/bwrap. pytest en Python de mise 3.14.9.
Config habitual ~/.config/opencode/opencode.json, agente gentleman existente.
NO imprimir options/apiKey ni secretos de config.
Aún NO se preparó el sandbox, configuración de candidatos ni runner nuevo.

## Pasos pendientes, en orden

1. Esperar/comprobar descarga y hashes. Mantener un solo proceso de descarga.
2. Crear directorio de resultados separado con manifiesto, versiones, baselines
   y plan congelado. Registrar literalmente cambios respecto a octubre.
3. Preparar entorno limitado de herramientas para pruebas (bwrap o usuario
   dedicado con alcance mínimo) y comprobar que fuera de workspace no escribe.
4. Guardar estado del servidor y plan de restauración; adquirir candado local.
   Comprobar no clientes activos. Preparar endpoint temporal solo accesible
   por túnel/local/autenticación. No habilitar tools root en llama-server.
5. Cargar Qwen3.5-9B con proyector, revisar log y memoria. Ajustar conservador
   conforme guías, medir 1 slot. Si falla, conservar error; no puntuar respuestas.
6. Correr cinco tareas con mismos prompts y graders, 900s/tarea. Registrar
   respuestas, archivos, score oculto, tests propios, latencia, pp/tg y memoria.
   Razonamiento con techo documentado para evitar loops de 30min; si cambia
   respecto a baseline señalarlo. No confundir resultado útil con token count.
7. Añadir fixtures ficticios iguales para ambos: WhatsApp (sin envío), JSON y
   herramientas simuladas; visión con imagen conocida verificable. Separar
   estas notas del 40/40 histórico, que no contiene visión/WhatsApp.
8. Probar 2 slots sólo en endpoint aislado tras validar 1: dos solicitudes
   cortas controladas, medir TTFT y tiempo de ambas, errores, RAM/VRAM.
   Verificar que realmente concurren y no sólo esperan bajo el router.
   No usar 64K por slot automáticamente: comparar un presupuesto definido.
9. Repetir con Gemma4: revisar soporte GGUF/Vulkan/template/tools/proyector,
   balancear expertos según SUS capas y memoria, nunca copiar ncmoe30 a ciegas.
10. Restaurar servicios/modelo original, liberar candado, cerrar túneles.
    Conservar resultados y candidatos hasta decisión del usuario; no cambiar
    default de OpenCode ni borrar modelos originales.
11. Entregar tabla puntuación/tiempo/memoria/visión/tools/2slots, fallos y
    limitaciones. Comparabilidad histórica explícita. No inventar tests faltantes.
    Recomendar por uso (Parrotflow vs refactor), no sólo ranking global.

## Memoria/skills

Se leyeron ia-local y model-eval. model-eval ofrece otra suite 18 preguntas
y jueces externos: no sustituir la matriz que Carlos pidió por esa suite ni
atribuir su umbral a estos 40 puntos. Si se añade, reportar por separado y seguir
sus reglas; no enviar datos privados a jueces.
No hay MCP Engram expuesto entre tools. CLI ~/.local/bin/engram v3.6.0 disponible.
Se puede guardar resumen con engram save --project polaris-local-ai.
No es necesario delegar a subagentes para continuar.
