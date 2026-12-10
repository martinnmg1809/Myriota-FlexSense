#!/usr/bin/env python3
"""Verifica que firmware/payload.h y payload.py coincidan bit a bit.

Compila el arnes de C para el host, lo corre con valores aleatorios y compara
contra el decodificador de Python. Si alguien cambia un ancho de campo en un
lado y no en el otro, esto falla.

    python3 test_payload.py
"""

import math
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from payload import ESQUEMA_LLUVIA, MAX_BYTES, decodificar

RAIZ = Path(__file__).resolve().parent
CASOS = 2000


def compilar(destino: Path) -> None:
    subprocess.run(
        ["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
         str(RAIZ / "firmware" / "payload_selftest.c"),
         "-I", str(RAIZ / "firmware"), "-o", str(destino), "-lm"],
        check=True,
    )


def cuantizar(valor: float, minimo: float, maximo: float, bits: int) -> float:
    """Réplica en Python de payload_put_scaled() + leer_escalado()."""
    niveles = (1 << bits) - 1
    valor = max(minimo, min(maximo, valor))
    crudo = int(((valor - minimo) / (maximo - minimo)) * niveles + 0.5)
    return minimo + (crudo / niveles) * (maximo - minimo)


def cuantizar_log(valor: float, minimo: float, maximo: float, bits: int) -> float:
    """Réplica en Python de payload_put_log() + leer_log()."""
    if valor <= 0.0:
        return 0.0
    niveles = (1 << bits) - 1
    valor = max(minimo, min(maximo, valor))
    norm = math.log(valor / minimo) / math.log(maximo / minimo)
    crudo = 1 + int(norm * (niveles - 1) + 0.5)
    return minimo * (maximo / minimo) ** ((crudo - 1) / (niveles - 1))


def main() -> int:
    campos = {c.nombre: c for c in ESQUEMA_LLUVIA.campos}
    print(ESQUEMA_LLUVIA.resumen())

    if not ESQUEMA_LLUVIA.entra():
        print("\nFALLA: el esquema no entra en 20 bytes")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        binario = Path(tmp) / "payload_selftest"
        try:
            compilar(binario)
        except subprocess.CalledProcessError:
            print("\nFALLA: no compila el arnes de C")
            return 1
        print(f"\narnes de C compilado; corriendo {CASOS} casos aleatorios...")

        rng = random.Random(20261207)
        fallas = 0

        for caso in range(CASOS):
            # 1 de cada 4 casos sin lluvia: el cero exacto es el caso más
            # frecuente en campo y el que la escala log trata especial.
            seco = rng.randrange(4) == 0
            entrada = {
                "secuencia": rng.randrange(0, 1 << 8),
                "tiempo": rng.randrange(0, 1 << 30),
                "acumulado_total": rng.uniform(0.0, 26214.3),
                "lluvia_periodo": 0.0 if seco else rng.uniform(0.0, 409.5),
                "intensidad_pico": 0.0 if seco else rng.uniform(0.1, 300.0),
                "intensidad_media": 0.0 if seco else rng.uniform(0.1, 300.0),
                "tipo_wmo": rng.randrange(0, 100),
                "tipos_vistos": rng.randrange(0, 1 << 6),
                "minutos_lluvia": rng.randrange(0, 1 << 10),
                "bateria": rng.uniform(2000.0, 3600.0),
            }
            args = [
                str(entrada["secuencia"]), str(entrada["tiempo"]),
                repr(entrada["acumulado_total"]), repr(entrada["lluvia_periodo"]),
                repr(entrada["intensidad_pico"]), repr(entrada["intensidad_media"]),
                str(entrada["tipo_wmo"]), str(entrada["tipos_vistos"]),
                str(entrada["minutos_lluvia"]), repr(entrada["bateria"]),
            ]
            res = subprocess.run([str(binario)] + args, capture_output=True, text=True)
            if res.returncode != 0:
                print(f"  caso {caso}: el arnes de C fallo: {res.stderr.strip()}")
                fallas += 1
                continue

            crudo = bytes.fromhex(res.stdout.strip())
            if len(crudo) > MAX_BYTES:
                print(f"  caso {caso}: {len(crudo)} bytes, excede {MAX_BYTES}")
                fallas += 1
                continue

            salida = decodificar(crudo, ESQUEMA_LLUVIA)

            for nombre, c in campos.items():
                esperado = entrada[nombre]
                obtenido = salida[nombre]
                if c.es_log:
                    esperado = cuantizar_log(esperado, c.minimo, c.maximo, c.bits)
                    if abs(obtenido - esperado) > 1e-9 * max(1.0, abs(esperado)):
                        print(f"  caso {caso}: {nombre} C={obtenido!r} Python={esperado!r}")
                        fallas += 1
                elif c.escalado:
                    esperado = cuantizar(esperado, c.minimo, c.maximo, c.bits)
                    if abs(obtenido - esperado) > 1e-9:
                        print(f"  caso {caso}: {nombre} C={obtenido!r} Python={esperado!r}")
                        fallas += 1
                else:
                    if obtenido - c.epoca != esperado:
                        print(f"  caso {caso}: {nombre} C={obtenido - c.epoca} "
                              f"Python={esperado}")
                        fallas += 1
            if fallas > 10:
                print("  ... demasiadas fallas, corto")
                break

    if fallas:
        print(f"\nFALLA: {fallas} discrepancias entre C y Python")
        return 1

    print(f"OK: {CASOS} casos, C y Python coinciden en todos los campos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
