#!/usr/bin/env python3
"""Verifica que firmware/payload.h y payload.py coincidan bit a bit.

Compila el arnes de C para el host, lo corre con valores aleatorios y compara
contra el decodificador de Python. Si alguien cambia un ancho de campo en un
lado y no en el otro, esto falla.

    python3 test_payload.py
"""

import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from payload import ESQUEMA_EJEMPLO, MAX_BYTES, decodificar

RAIZ = Path(__file__).resolve().parent
CASOS = 2000


def compilar(destino: Path) -> None:
    subprocess.run(
        ["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
         str(RAIZ / "firmware" / "payload_selftest.c"),
         "-I", str(RAIZ / "firmware"), "-o", str(destino)],
        check=True,
    )


def cuantizar(valor: float, minimo: float, maximo: float, bits: int) -> float:
    """Réplica en Python de payload_put_scaled() + leer_escalado()."""
    niveles = (1 << bits) - 1
    valor = max(minimo, min(maximo, valor))
    crudo = int(((valor - minimo) / (maximo - minimo)) * niveles + 0.5)
    return minimo + (crudo / niveles) * (maximo - minimo)


def main() -> int:
    campos = {c.nombre: c for c in ESQUEMA_EJEMPLO.campos}
    print(ESQUEMA_EJEMPLO.resumen())

    if not ESQUEMA_EJEMPLO.entra():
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
            entrada = {
                "secuencia": rng.randrange(0, 1 << 8),
                "tiempo": rng.randrange(0, 1 << 30),
                "temperatura": rng.uniform(-40.0, 85.0),
                "humedad": rng.uniform(0.0, 100.0),
                "presion": rng.uniform(300.0, 1100.0),
                "bateria": rng.uniform(2000.0, 3600.0),
                "estado": rng.randrange(0, 1 << 4),
            }
            args = [
                str(entrada["secuencia"]), str(entrada["tiempo"]),
                repr(entrada["temperatura"]), repr(entrada["humedad"]),
                repr(entrada["presion"]), repr(entrada["bateria"]),
                str(entrada["estado"]),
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

            salida = decodificar(crudo, ESQUEMA_EJEMPLO)

            for nombre, c in campos.items():
                esperado = entrada[nombre]
                obtenido = salida[nombre]
                if c.escalado:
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
