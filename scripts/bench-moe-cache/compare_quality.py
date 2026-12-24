#!/usr/bin/env python3
"""Compara dos corridas de quality_battery.py y decide con reglas fijas.

Las salidas se etiquetan a ciegas: A y B se renombran X e Y al azar y el mapa
queda en `clave.json`. La puntuacion automatica no mira el nombre del lado.

Uso:
  python3 compare_quality.py --a DIR_A --b DIR_B --out informe.md [--seed 7]

Tareas deterministas (exacta, json, codigo) se puntuan solas. Las de rubrica
se imprimen lado a lado para puntuar a mano; este script no las aprueba.
"""
import argparse
import json
import pathlib
import random
import re
import subprocess
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent


def cargar(d):
    ruta = pathlib.Path(d) / "salidas.jsonl"
    filas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        fila = json.loads(linea)
        filas[(fila["prompt"], fila["rep"])] = fila
    return filas


def norm(t):
    return re.sub(r"\s+", " ", (t or "").strip()).upper()


def hora(texto):
    m = re.search(r"(\d{1,2}):(\d{2})", texto or "")
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def puntuar(pregunta, texto):
    tipo = pregunta["tipo"]
    if tipo == "exacta":
        if pregunta["id"] == "razonamiento":
            return hora(texto) == pregunta["esperado"], hora(texto)
        return norm(texto).startswith(norm(pregunta["esperado"])), (texto or "").strip()[:40]
    if tipo == "json":
        try:
            datos = json.loads(re.sub(r"^```(?:json)?|```$", "", (texto or "").strip(), flags=re.MULTILINE))
        except Exception:  # noqa: BLE001
            return False, "json invalido"
        ok = True
        for k, v in pregunta["esperado"].items():
            if k not in datos:
                ok = False
            elif isinstance(v, (int, float)) and isinstance(datos[k], str):
                try:
                    datos[k] = float(re.sub(r"[^\d.]", "", datos[k]))
                except ValueError:
                    pass
            if str(datos.get(k)).strip().lower() != str(v).strip().lower():
                ok = False
        return ok, {k: datos.get(k) for k in pregunta["esperado"]}
    if tipo == "codigo":
        codigo = re.sub(r"^```(?:python)?|```$", "", (texto or "").strip(), flags=re.MULTILINE)
        if "def contar_palabras" not in codigo:
            return False, "sin funcion"
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(codigo)
            ruta = f.name
        prueba = (
            "import sys; sys.path.insert(0, sys.argv[1])\n"
            "from importlib import import_module\n"
            "m = import_module(sys.argv[2])\n"
            "r = m.contar_palabras('El perro y el gato, de la casa. Perro!')\n"
            "assert r.get('perro') == 2, r\n"
            "assert 'el' not in r and 'y' not in r and 'de' not in r and 'la' not in r, r\n"
            "print('ok')\n"
        )
        try:
            out = subprocess.run(
                [sys.executable, "-c", prueba, str(pathlib.Path(ruta).parent), pathlib.Path(ruta).stem],
                capture_output=True, text=True, timeout=20, check=False,
            )
            return out.returncode == 0 and "ok" in out.stdout, (out.stdout or out.stderr).strip()[:80]
        except Exception as e:  # noqa: BLE001
            return False, str(e)[:80]
    return None, (texto or "").strip()[:60]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args()

    spec = {q["id"]: q for q in json.loads((AQUI / "prompts.json").read_text())["prompts"]}
    a, b = cargar(args.a), cargar(args.b)
    claves = sorted(set(a) | set(b))
    rnd = random.Random(args.seed)

    lineas = ["# Informe de calidad (ciego)", "", f"Pares: {len(claves)}", f"Semilla: {args.seed}", ""]
    # El lado ciego se sortea UNA vez para toda la corrida; si se sortea por
    # par, los totales de X e Y mezclan configuraciones distintas.
    a_es_x = rnd.choice([True, False])
    mapa = {"A": "X" if a_es_x else "Y", "B": "Y" if a_es_x else "X"}
    puntaje = {"X": 0, "Y": 0, "manual": 0}

    for clave in claves:
        if clave not in a or clave not in b:
            lineas.append(f"- falta el par {clave}")
            continue
        px = a[clave] if a_es_x else b[clave]
        py = b[clave] if a_es_x else a[clave]
        q = spec[clave[0]]
        okx, detx = puntuar(q, px.get("texto", ""))
        oky, dety = puntuar(q, py.get("texto", ""))
        if okx is None:
            puntaje["manual"] += 1
            lineas += [f"## {clave[0]} rep {clave[1]} (rubrica, revisar a mano)", "",
                       f"**X:** {px.get('texto','')[:700]}", "", f"**Y:** {py.get('texto','')[:700]}", ""]
            continue
        puntaje["X"] += int(bool(okx))
        puntaje["Y"] += int(bool(oky))
        marca = "" if okx == oky else ("  <-- distinto" if okx else "  <-- distinto")
        lineas.append(f"- {clave[0]} rep {clave[1]}: X={'ok' if okx else 'falla'} Y={'ok' if oky else 'falla'}{marca}")
        if not okx or not oky:
            lineas.append(f"  - X: {detx}\n  - Y: {dety}")

    lineas += ["", "## Totales deterministas", "",
               f"- X: {puntaje['X']}  Y: {puntaje['Y']}  (rubricas a mano: {puntaje['manual']})", "",
               "Una diferencia de 1 punto en 3 repeticiones puede ser ruido; repetir antes de concluir.", ""]
    pathlib.Path(args.out).write_text("\n".join(lineas), encoding="utf-8")
    (pathlib.Path(args.out).parent / "clave.json").write_text(json.dumps(mapa, indent=2), encoding="utf-8")
    print(f"informe: {args.out}\nclave: {pathlib.Path(args.out).parent / 'clave.json'}")


if __name__ == "__main__":
    main()
