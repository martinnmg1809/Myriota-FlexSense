#!/usr/bin/env python3
"""Decodifica el payload de 8 bytes que envia la prueba del FlexSense.

Estructura (empaquetada, little-endian, igual que el struct en src/main.c):
    uint16  secuencia    bytes 0-1
    uint32  tiempo       bytes 2-5   (Unix epoch, reloj sincronizado por GNSS)
    uint16  bateria_mv   bytes 6-7

Uso:
    python3 decodificar.py 0500a1b2c3d40c0a
    python3 decodificar.py 0500a1b2c3d40c0a 0600a2b2c3d40c0a
"""

import struct
import sys
from datetime import datetime, timezone

FORMATO = "<HIH"
LARGO = struct.calcsize(FORMATO)  # 8


def decodificar(hex_payload: str) -> dict:
    limpio = "".join(c for c in hex_payload if c in "0123456789abcdefABCDEF")

    # La red satelital puede rellenar el mensaje hasta el tamano del slot.
    # Tomamos solo los primeros 8 bytes y descartamos el padding.
    if len(limpio) < LARGO * 2:
        raise ValueError(f"payload demasiado corto: {len(limpio)//2} bytes, se esperaban {LARGO}")
    utiles = bytes.fromhex(limpio[: LARGO * 2])

    secuencia, tiempo, bateria_mv = struct.unpack(FORMATO, utiles)
    return {
        "secuencia": secuencia,
        "tiempo_unix": tiempo,
        "fecha_utc": datetime.fromtimestamp(tiempo, timezone.utc).isoformat() if tiempo else None,
        "bateria_mv": bateria_mv,
        "alimentacion": "externa (USB)" if bateria_mv == 0 else "bateria",
        "padding_descartado": (len(limpio) - LARGO * 2) // 2,
    }


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    for payload in argv[1:]:
        try:
            d = decodificar(payload)
        except ValueError as e:
            print(f"{payload}: ERROR {e}")
            continue
        print(
            f"sec={d['secuencia']:<5} {d['fecha_utc']}  "
            f"bat={d['bateria_mv']}mV ({d['alimentacion']})"
            + (f"  [+{d['padding_descartado']}B padding]" if d["padding_descartado"] else "")
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
