#!/usr/bin/env python3
"""Lee el CSV de Access Times de Device Manager y dice cuándo salir.

Los tiempos del CSV están en UTC. Se muestran también en hora local.

    python3 pasos.py                    # próximos pasos desde ahora
    python3 pasos.py --todos            # la ventana completa
    python3 pasos.py --minimo 40        # solo elevación >= 40 grados
"""

import argparse
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CSV_POR_DEFECTO = Path(__file__).resolve().parent / "datos" / "access_times.csv"

# El fix GNSS tarda 90-120 s. Hay que estar afuera y encendido antes del paso.
MARGEN_GNSS_MIN = 5


def leer(ruta: Path) -> list[dict]:
    pasos = []
    with open(ruta, newline="") as f:
        for fila in csv.DictReader(f, skipinitialspace=True):
            if not fila.get("Start"):
                continue
            try:
                ini = datetime.strptime(fila["Start"].strip(), "%Y-%m-%d %H:%M:%S")
                fin = datetime.strptime(fila["End"].strip(), "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            pasos.append({
                "inicio": ini.replace(tzinfo=timezone.utc),
                "fin": fin.replace(tzinfo=timezone.utc),
                "duracion": fin - ini,
                "elevacion": float(fila["Elevation"]),
            })
    return sorted(pasos, key=lambda p: p["inicio"])


def calidad(p: dict) -> str:
    """Elevación alta = el satélite pasa más cerca del cenit = mejor enlace."""
    e, seg = p["elevacion"], p["duracion"].total_seconds()
    if e >= 60 and seg >= 300:
        return "EXCELENTE"
    if e >= 40 and seg >= 240:
        return "buena"
    if e >= 25:
        return "regular"
    return "marginal"


def mostrar(pasos: list[dict], ahora: datetime, limite: int | None):
    local = ahora.astimezone()
    offset = local.utcoffset()
    print(f"Ahora: {ahora:%Y-%m-%d %H:%M} UTC  =  {local:%H:%M} local "
          f"(UTC{offset.total_seconds() / 3600:+.0f})\n")

    mostrados = 0
    for p in pasos:
        if limite is not None and mostrados >= limite:
            break
        falta = p["inicio"] - ahora
        if falta.total_seconds() < -p["duracion"].total_seconds():
            continue  # ya terminó

        loc = p["inicio"].astimezone()
        mins = int(falta.total_seconds() // 60)
        if mins < 0:
            cuando = "EN CURSO"
        elif mins < 60:
            cuando = f"en {mins} min"
        elif mins < 60 * 24:
            cuando = f"en {mins // 60}h {mins % 60}m"
        else:
            cuando = f"en {mins // 1440}d {(mins % 1440) // 60}h"

        salir = p["inicio"] - timedelta(minutes=MARGEN_GNSS_MIN)
        print(f"  {loc:%a %d-%b %H:%M} local  ({p['inicio']:%H:%M} UTC)  "
              f"{int(p['duracion'].total_seconds()) // 60}:"
              f"{int(p['duracion'].total_seconds()) % 60:02d}  "
              f"elev {p['elevacion']:5.1f}°  {calidad(p):<10} {cuando}")
        if mostrados == 0:
            print(f"      -> encendé el módulo afuera antes de "
                  f"{salir.astimezone():%H:%M} local (margen para el fix GNSS)")
        mostrados += 1


def estadisticas(pasos: list[dict]):
    if not pasos:
        return
    print("\n=== Estadísticas de la ventana ===")
    desde, hasta = pasos[0]["inicio"], pasos[-1]["fin"]
    dias = (hasta - desde).total_seconds() / 86400
    print(f"Ventana: {desde:%d-%b %H:%M} a {hasta:%d-%b %H:%M} UTC ({dias:.1f} días)")
    print(f"Pasos: {len(pasos)}  ->  {len(pasos) / dias:.1f} por día")

    buenos = [p for p in pasos if calidad(p) in ("EXCELENTE", "buena")]
    print(f"De calidad buena o mejor: {len(buenos)} ({len(buenos) / dias:.1f} por día)")

    huecos = []
    for a, b in zip(pasos, pasos[1:]):
        h = (b["inicio"] - a["fin"]).total_seconds() / 3600
        if h > 0:
            huecos.append((h, a["fin"]))
    if huecos:
        huecos.sort(reverse=True)
        print(f"\nHueco más largo sin cobertura: {huecos[0][0]:.1f} h "
              f"(desde {huecos[0][1].astimezone():%a %d-%b %H:%M} local)")
        print("Los 3 huecos mayores:")
        for h, desde_h in huecos[:3]:
            print(f"  {h:4.1f} h  desde {desde_h.astimezone():%a %d-%b %H:%M} local")
        promedio = sum(h for h, _ in huecos) / len(huecos)
        print(f"Hueco promedio: {promedio:.1f} h")

    print("\nEsto define el peor caso de latencia: un mensaje encolado justo")
    print(f"después de un paso espera hasta {huecos[0][0]:.1f} h en el peor caso.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?", default=str(CSV_POR_DEFECTO))
    ap.add_argument("--todos", action="store_true", help="mostrar la ventana completa")
    ap.add_argument("--minimo", type=float, default=0.0, help="elevación mínima en grados")
    args = ap.parse_args()

    ruta = Path(args.csv)
    if not ruta.exists():
        print(f"No existe: {ruta}", file=sys.stderr)
        return 1

    pasos = leer(ruta)
    if not pasos:
        print("El CSV no tiene pasos legibles", file=sys.stderr)
        return 1

    filtrados = [p for p in pasos if p["elevacion"] >= args.minimo]
    ahora = datetime.now(timezone.utc)

    titulo = "Todos los pasos" if args.todos else "Próximos pasos"
    if args.minimo:
        titulo += f" con elevación >= {args.minimo}°"
    print(f"=== {titulo} ===\n")
    mostrar(filtrados, ahora, None if args.todos else 8)
    estadisticas(pasos)
    return 0


if __name__ == "__main__":
    sys.exit(main())
