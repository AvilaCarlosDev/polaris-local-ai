#!/usr/bin/env python3
"""Bateria de calidad: 6 prompts de perfil Hermes contra un endpoint compatible.

Guarda las salidas crudas, sin etiqueta de configuracion, para puntuar a ciegas.

Uso:
  python3 quality_battery.py --url http://127.0.0.1:8085 --out docs/evidence/2026-12-06-moe-cache/calidad-A \
      --reps 3 [--key ...] [--model ID]

La clave se toma de --key, de IA_API_KEY o de ~/.config/ia/secrets.env.
No imprime la clave.
"""
import argparse
import json
import os
import pathlib
import sys
import time
import urllib.request

AQUI = pathlib.Path(__file__).resolve().parent


def clave(arg):
    if arg:
        return arg
    if os.environ.get("IA_API_KEY"):
        return os.environ["IA_API_KEY"]
    env = pathlib.Path.home() / ".config" / "ia" / "secrets.env"
    if env.exists():
        for linea in env.read_text().splitlines():
            if linea.startswith("IA_API_KEY="):
                return linea.split("=", 1)[1].strip().strip('"\'')
    return ""


def pedir(url, datos, clave_api):
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(datos).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {clave_api}",
        },
    )
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())


def listar_modelos(url, clave_api):
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/models",
        headers={"Authorization": f"Bearer {clave_api}"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return [m["id"] for m in json.loads(r.read()).get("data", [])]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--reps", type=int, default=3)
    p.add_argument("--key", default="")
    p.add_argument("--model", default="")
    args = p.parse_args()

    key = clave(args.key)
    if not key:
        sys.exit("falta la clave (--key, IA_API_KEY o ~/.config/ia/secrets.env)")

    modelos = listar_modelos(args.url, key)
    if not modelos:
        sys.exit("el servidor no publica modelos en /v1/models")
    modelo = args.model or modelos[0]

    spec = json.loads((AQUI / "prompts.json").read_text())
    salida = pathlib.Path(args.out)
    salida.mkdir(parents=True, exist_ok=True)
    destino = salida / "salidas.jsonl"

    with destino.open("a", encoding="utf-8") as f:
        for rep in range(1, args.reps + 1):
            for q in spec["prompts"]:
                cuerpo = {
                    "model": modelo,
                    "messages": [
                        {"role": "system", "content": q["sistema"]},
                        {"role": "user", "content": q["texto"]},
                    ],
                    "temperature": 0,
                    "top_p": 1,
                    "max_tokens": q.get("max_tokens", 512),
                    "stream": False,
                }
                t0 = time.time()
                try:
                    r = pedir(args.url, cuerpo, key)
                    txt = r["choices"][0]["message"].get("content") or ""
                    uso = r.get("usage", {})
                    fila = {
                        "prompt": q["id"],
                        "rep": rep,
                        "modelo": modelo,
                        "s": round(time.time() - t0, 2),
                        "texto": txt,
                        "uso": uso,
                    }
                except Exception as e:  # noqa: BLE001
                    fila = {"prompt": q["id"], "rep": rep, "error": str(e)[:300]}
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
                f.flush()
                print(f"{q['id']} rep={rep} {fila.get('s', 'error')}", flush=True)

    print(f"listo: {destino}")


if __name__ == "__main__":
    main()
