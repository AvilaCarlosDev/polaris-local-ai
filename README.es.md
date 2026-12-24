# polaris-local-ai

[English](README.md) · **Español**

<p align="center">
<a href="https://github.com/AvilaCarlosDev/polaris-local-ai/actions/workflows/ci.yml"><img src="https://github.com/AvilaCarlosDev/polaris-local-ai/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/AvilaCarlosDev/polaris-local-ai" alt="Licencia: MIT"></a>
<a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases"><img src="https://img.shields.io/github/v/release/AvilaCarlosDev/polaris-local-ai" alt="Release"></a>
<a href="docs/HARDWARE.md"><img src="https://img.shields.io/badge/AMD-RX%20580%208%20GB-orange" alt="Corre en AMD RX 580 8 GB"></a>
</p>

**Una pila de IA completa y local — texto, visión y generación de imágenes — en
una AMD Radeon RX 580 2048SP (8 GB de VRAM) con 32 GB de RAM.** Sin nube, sin
facturas de API. También sirve como motor de inferencia para agentes de programación y asistentes de IA (OpenCode, Hermes Agent).

**Lo que estás viendo:** una escena de demostración renderizada y codificada en la RX 580. Muestra el equipo haciendo trabajo real de principio a fin, no la salida de un modelo por sí sola.

<p align="center"><a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero-scene-720.mp4"><img src="docs/media/hero-scene-preview.webp" width="720" alt="FLOATING ISLAND MIRAGE: diorama voxel con una isla flotante, un sombrero de paja gigante, palmeras y un velero, con la cámara orbitando"></a><br>
<sub><a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero-scene-720.mp4">FLOATING ISLAND MIRAGE (29 s)</a> — 870 frames renderizados y codificados en la máquina local, título generado por el qwen2.5-7b local</sub></p>

**Segundo clip:** un comando lista todos los modelos que sirve el router, una petición de chat se responde en 6,1 s y arranca una generación de imagen con SD 3.5. Todo corre en la RX 580; nada sale de la máquina.

<p align="center"><a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero.mp4"><img src="docs/media/hero-preview.webp" width="720" alt="El stack listando sus modelos por categoría, respondiendo un chat en 6,1 s y arrancando una generación con SD 3.5"></a><br>
<sub><a href="https://github.com/AvilaCarlosDev/polaris-local-ai/releases/download/v0.2.0/hero.mp4">video completo (29 s)</a> — una corrida real: 57 s de reloj, reproducido a 2×</sub></p>

> **Inspirado en [Strata](https://github.com/Niko1221/Strata).**
> Strata demostró que un stack de inferencia local serio se puede empaquetar
> para que una persona normal lo ejecute en una PC normal. Este repositorio
> sigue esa misma idea: un script de instalación, una API compatible con OpenAI
> en localhost, documentación con números reales — pero para hardware más
> antiguo y con otro motor. Aquí no hay código de Strata. Créditos a su autor
> por el concepto y por el estándar que fijó.
> Ver [NOTICE](NOTICE) para el aviso de atribución completo.

---

## Por qué existe

Strata apunta a tarjetas de 12 GB o más, de la serie RX 6800 en adelante, y su
ruta AMD requiere ROCm 7, que dejó atrás la arquitectura Polaris hace años. Una
RX 580 — todavía muy común — queda fuera de su alcance.

A esta pila eso no le importa. Corre sobre **Vulkan a través del driver RADV de
Mesa**, que soporta Polaris perfectamente, y se apoya en **32 GB de RAM del
sistema** para los modelos que no caben en 8 GB de VRAM. El resultado: siete
modelos de texto/visión (nueve ids) —hasta dos MoE de 35 B con 3 B activos— y
SD 3.5 Medium para imágenes, todos accesibles a través de un único endpoint
compatible con OpenAI.

## Qué obtienes

| | |
|---|---|
| **Texto** | 7 modelos de texto/visión (9 ids): Qwen2.5 Coder 1.5 B, Qwen2.5-VL 3 B, Ornith 1.5 9 B, Qwen3.5 9 B, Gemma 4 26B-A4B, Qwen3.6-35B-A3B y Ornith 1.5 35B-A3B, intercambiados bajo demanda |
| **Visión** | Qwen2.5-VL 3 B, Qwen3.5 9 B y Gemma 4 con sus proyectores mmproj |
| **Imágenes** | SD 3.5 Medium a través de stable-diffusion.cpp, cargada bajo demanda y liberada antes de volver al texto |
| **API** | Un endpoint compatible con OpenAI, una API key, 9 ids de texto/visión + generación de imágenes |
| **Selector** | `ia-models` lista todos los ids que sirve el router, agrupados por categoría |
| **Agente** | Motor backend de OpenCode y Hermes Agent, evaluado con una matriz de tareas y correctores ocultos |
| **Huella** | Corre en un LXC de Debian sobre un host Proxmox, o en bare metal |

Los números medidos, los pasos de instalación, la guía de modelos y todo lo que
se rompió en el camino están en [`docs/`](docs/):

- [EXPECTATIONS.md](docs/EXPECTATIONS.md) — **empieza por aquí**: qué esperar y cómo usarlo bien
- [HARDWARE.md](docs/HARDWARE.md) — qué corre en esta tarjeta y qué no
- [BENCHMARKS.md](docs/BENCHMARKS.md) — tokens/segundo, cold vs warm, latencia de agente — medido
- [RELEASE-COMPARISON.md](docs/RELEASE-COMPARISON.md) — comparativa controlada y validación imagen→texto
- [MODELS.md](docs/MODELS.md) — qué modelo para cada tarea
- [SETUP.md](docs/SETUP.md) — instalación desde cero
- [PORTABLE.md](docs/PORTABLE.md) — la segunda máquina: llama.cpp en RAM normal, en una laptop sin GPU
- [HERMES.md](docs/HERMES.md) — usarlo como motor de agentes
- [STRATA.md](docs/STRATA.md) — **el cambio de motor del 35B**: qué cambió, en qué se basa, comparación medida, configuración, trampas y rollback
- [LOCAL-STABILITY.md](docs/LOCAL-STABILITY.md) — límites de contexto, slots y clientes que mantienen estables a los agentes
- [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — los bugs que encontramos

> **Diciembre 2026 — el motor del 35B es Strata.** A través del port comunitario
> de gfx803, el modelo grande corre en Strata v0.2.30 en lugar de llama.cpp:
> prefill de 7.938 tokens **105 → 177 tok/s**, decode **17,9 → 26,9 tok/s**, y un
> turno de agente con 16 K de contexto arranca en **0,84 s** en vez de
> re-procesar el prompt. Mismo id en el router, mismos clientes. El 9B, el
> Portero de 4B y los embeddings siguen en llama.cpp. Números, configuración y
> las trampas que costaron tiempo real están en [STRATA.md](docs/STRATA.md).

## Últimos resultados

Medido en esta máquina, con las filas crudas en [`docs/evidence/`](docs/evidence/).
Las tablas completas están en [BENCHMARKS.md](docs/BENCHMARKS.md).

### Diciembre 2026 — Strata en gfx803, MTP y ventana de 96K

| Qué | Medido en la RX 580 |
|---|---|
| Prefill del MoE de 35B, 7.938 tokens | **105 → 177 tok/s** (llama.cpp → Strata) |
| Decode del MoE de 35B | **17,9 → 26,9 tok/s** |
| Prompt frío de 1.439 tokens | **16,1 → 158,5 tok/s** de prefill (89,6 s → 9,1 s) |
| Prefijo de 7.938 tokens repetido | **99–429 ms** (7.933 de 7.937 tokens reutilizados) |
| Decodificación especulativa MTP (`draft-mtp`, n=2) | código 400 tok **18,8 → 26,6 tok/s**; edición **18,6 → 24,8 tok/s** |
| Contexto de 96K | prefill ~190 tok/s lineal: prompt frío de 61.860 tokens en 322 s; prefijo tibio 0,45 s; decode 20–25 tok/s |
| Batería de calidad (12 tareas con corrector) | **12/12** directo y **12/12** vía Hermes; mediana 10,2 s directo vs 58,6 s vía Hermes |
| Compresión de Hermes a 60K tokens | **241,1 s**; 28.776 tokens recuperados; turno completo 289,7 s |

Detalles: [STRATA.md](docs/STRATA.md) y
[BENCHMARKS.md](docs/BENCHMARKS.md#strata-on-gfx803--2026-12-14).

### 25 y 26 de octubre — matriz de agentes y elección de modelos

**Matriz de tareas de agente**: cinco tareas de código y extracción, calificadas
por correctores ocultos, las mismas para todos los modelos:

| Modelo | OpenCode 2.1.2 | Hermes | Uso actual |
|---|---:|---:|---|
| **Ornith 1.5 35B-A3B** | **39/40** | **39/40** | predeterminado de OpenCode; razona, así que el chat corto es más lento (38,7 s) |
| Qwen3.6-35B-A3B (+ `ngram-mod`) | 38/40 | 38/40 | respaldo rápido, sin razonamiento (chat corto 7,6 s) |
| Ornith 1.5 9B | — | 37/40 | predeterminado de Hermes |

**Qwen3.6-35B-A3B en 8 GB:** 7,2 GB de VRAM con 64 K de contexto y
`--n-cpu-moe 30`; lectura ~240 tok/s, escritura 18,8 tok/s, carga en frío 21,5 s.
La misma tarea real de OpenCode (escribir `semver.py` con pruebas) bajó de
**805 s** con la configuración vieja de Qwen3-30B a **244 s, con 23/23 pruebas en verde**.

**Decodificación especulativa (`ngram-mod`):** devolver un archivo editado pasa
de 17,0 a **27,4 tok/s**, sin modelo borrador ni VRAM extra.

**Prompt de agente más chico:** la primera petición de OpenCode bajó de 32.463
a 18.231 tokens recortando skills y herramientas del lado del cliente.

**Imágenes:** SD 3.5 Medium a 512² para borradores (61–74 s) y a 768² para la
versión final (135 s). SD 1.5 se retiró el 2026-11-08.

Qwen2.5 7B, Qwen2.5 Coder 7B y Qwen3-30B-A3B se retiraron el 2026-10-26; los
alias `general` y `code` ahora apuntan a Ornith 9B y Qwen3.6, así que los
clientes viejos siguen funcionando. Ver [CHANGELOG.md](CHANGELOG.md).

## Cómo se siente en la práctica

Medido en esta máquina, no estimado (corridas del 6 al 8 de octubre, con los modelos
de esa semana; la fila de imagen es de la comparativa del 22 de octubre). Mismo
prompt, mismo modelo, dos estados:

| Situación | Tiempo total |
|---|---:|
| Llamada **warm**, modelo ya cargado | **3,1 – 14,1 s** |
| Llamada **cold**, recién después de un swap | **11,0 – 55,0 s** |
| Primer mensaje a un agente, sesión nueva | **~161 s** |
| Cada mensaje posterior en esa misma sesión | **~21 – 25 s** |
| Chat justo después de generar una imagen, conversación de 23K tokens | **1,8 – 2,1 s** |

**La fila 1 vs la fila 2 es el swap** — 7,9–38,5 s para reiniciar llama-server
con los pesos nuevos. Con prompts cortos, la velocidad de generación fue la misma
en ambos estados (21–99 tok/s): la llamada fría pagó la carga, no una generación más
lenta. Mantén un solo modelo cargado durante toda la sesión y vives en la fila 1.

**La fila 2 vs la fila 3 es el agente, no la GPU.** Hermes envía un prompt de
**~20.100 tokens** (55 KB de identidad más 27 esquemas de tools), así que el
modelo se tarda ~124 s en leer tu frase antes de responderla en ~2,5 s. El
caché de prompts reduce eso a 25–71 tokens a partir del segundo turno, y ~11,7 s
de cada turno son el CLI del agente reiniciándose en cada invocación.

**La última fila es la caché KV sobreviviendo a una imagen.** Desde v0.4.0 el router
restaura la conversación antes de responder, en vez de releer 23K tokens
(~208 s antes del arreglo). Ver
[RELEASE-COMPARISON.md](docs/RELEASE-COMPARISON.md).

Desglose completo:
[BENCHMARKS.md](docs/BENCHMARKS.md) ·
[Qué esperar y cómo usarlo](docs/EXPECTATIONS.md).

## Primeros pasos

```bash
./setup.sh
```

El script verifica tu GPU, el driver Vulkan, la RAM y el disco, construye lo
que falte, instala las units de systemd y arranca el router. Los servicios de
imagen quedan apagados al arrancar; el router los inicia cuando se pide una imagen. Se niega a
continuar si tu hardware no puede correr el stack — ver
[HARDWARE.md](docs/HARDWARE.md) para los requisitos exactos.

Después:

```bash
export IA_API_KEY=your-key
curl http://127.0.0.1:8090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $IA_API_KEY" \
  -d '{"model":"ornith-1.5-9b-q4_k_m",
       "messages":[{"role":"user","content":"Hello"}]}'
```

## Elegir un modelo

Preguntale al router qué sirve en lugar de adivinarlo de la documentación:

```bash
ia-models               # todos los ids, agrupados por categoría
ia-models -c vision     # una sola categoría
ia-models --json        # lista cruda para scripts
```

| Categoría | Ids | Cuándo usarla |
|---|---|---|
| `texto` | Qwen2.5 Coder 1.5 B, Ornith 1.5 9 B (y una variante `-nothink`) | chat, resúmenes, código |
| `vision` | Qwen2.5-VL 3 B | la tarea involucra una imagen |
| `multitarea` | Ornith 1.5 35B-A3B, Qwen3.6-35B-A3B (y una variante `-ngram`), Qwen3.5 9B, Gemma 4 26B-A4B, 3 B activos | trabajo de agente, prompts largos, edición de código, visión |
| `imagen` | SD 3.5 Medium (id `sd35`, alias `imagen`) | quieres una imagen |
| `audio` | whisper medium | transcripción — servicio aparte, listado solo si está instalado |

Qwen3.5 9B y Gemma 4 26B-A4B también leen imágenes con sus proyectores
`mmproj`; figuran en `multitarea`. Las categorías salen del endpoint mismo
(`GET /v1/models`), así que la lista
siempre dice la verdad: un `*` marca el modelo cargado en este momento, y nada
de la tabla puede desincronizarse de lo que el router corre de verdad. Los
trade-offs modelo por modelo están en [MODELS.md](docs/MODELS.md).

## Estructura del repositorio

```
router.py              Router compatible con OpenAI: intercambia modelos bajo demanda
image-mcp.py           Puente de generación de imágenes
clients/ia-imagen      CLI para generar una imagen y guardarla localmente
clients/ia-models      CLI que lista todos los modelos, agrupados por categoría
scripts/hero-demo.sh   El script detrás del video de arriba — córrelo tú mismo
scripts/bench-*.py     Benchmarks reproducibles detrás de los números de docs/
scripts/bench-agents/  Matriz de tareas de agente (OpenCode + Hermes) con correctores ocultos
scripts/bench-spec/    Mediciones de decodificación especulativa y de Bonsai 27B
systemd/               Las units que corren el stack
docs/                  Notas de hardware, benchmarks, instalación, gotchas
setup.sh               Instalador de una sola ejecución
```

## Créditos y licencia

- **[Strata](https://github.com/Niko1221/Strata)** — MIT, de su autor. La
  inspiración para el alcance y el empaquetado de este proyecto, y desde
  diciembre de 2026 el motor del MoE de 35B a través del port comunitario de
  gfx803 (créditos en [NOTICE](NOTICE)). No es un fork; aquí no hay código
  fuente de Strata.
- **[llama.cpp](https://github.com/ggml-org/llama.cpp)** — motor de inferencia
  de los modelos de texto/visión más chicos (1.5 B–9 B).
- **[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp)** —
  el motor de imágenes.
- **[Qwen](https://qwen.ai/)**, **Google DeepMind (Gemma 4)**, **Ornith**,
  **ISTA-DASLab** — las familias de modelos usadas acá; cada una con su propia
  licencia.

Este repositorio tiene licencia MIT. Los pesos de los modelos **no** están
incluidos y conservan sus propias licencias.
