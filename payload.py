#!/usr/bin/env python3
"""Decodificador de payloads satelitales empaquetados a nivel de bit.

Es el espejo exacto de firmware/payload.h. El orden de bits es MSB primero,
igual que en C. test_payload.py compila el empaquetador de C, lo corre con
valores aleatorios y verifica que este decodificador devuelva lo mismo:
si alguien toca un lado y no el otro, el test falla.

Uso como libreria:
    from payload import Esquema, Campo, decodificar
Uso desde la terminal:
    python3 payload.py 1a2b3c4d...
"""

from dataclasses import dataclass
from datetime import datetime, timezone

MAX_BYTES = 20


class LectorBits:
    """Lee campos de ancho arbitrario, MSB primero."""

    def __init__(self, datos: bytes):
        self.datos = datos
        self.pos = 0

    @property
    def bits_disponibles(self) -> int:
        return len(self.datos) * 8 - self.pos

    def leer(self, bits: int) -> int:
        if not 1 <= bits <= 32:
            raise ValueError(f"ancho invalido: {bits} bits")
        if bits > self.bits_disponibles:
            raise ValueError(
                f"faltan datos: se pidieron {bits} bits y quedan {self.bits_disponibles}"
            )
        valor = 0
        for i in range(bits):
            p = self.pos + i
            bit = (self.datos[p // 8] >> (7 - (p % 8))) & 1
            valor = (valor << 1) | bit
        self.pos += bits
        return valor

    def leer_escalado(self, bits: int, minimo: float, maximo: float) -> float:
        """Inversa de payload_put_scaled(): cuantizado -> valor real."""
        niveles = (1 << bits) - 1
        return minimo + (self.leer(bits) / niveles) * (maximo - minimo)


@dataclass(frozen=True)
class Campo:
    nombre: str
    bits: int
    minimo: float | None = None   # si está, el campo es escalado
    maximo: float | None = None
    unidad: str = ""
    # Desplazamiento para timestamps compactos: valor_real = crudo + epoca
    epoca: int = 0

    @property
    def escalado(self) -> bool:
        return self.minimo is not None and self.maximo is not None


class Esquema:
    def __init__(self, nombre: str, campos: list[Campo]):
        self.nombre = nombre
        self.campos = campos

    @property
    def bits(self) -> int:
        return sum(c.bits for c in self.campos)

    @property
    def bytes(self) -> int:
        return (self.bits + 7) // 8

    def entra(self) -> bool:
        return self.bytes <= MAX_BYTES

    def resumen(self) -> str:
        filas = [f"{self.nombre}: {self.bits} bits = {self.bytes} bytes de {MAX_BYTES}"]
        for c in self.campos:
            rango = f"  [{c.minimo} .. {c.maximo}]" if c.escalado else ""
            paso = ""
            if c.escalado:
                paso = f"  paso {(c.maximo - c.minimo) / ((1 << c.bits) - 1):.4g}{c.unidad}"
            filas.append(f"  {c.nombre:<14} {c.bits:>2} bits{rango}{paso}")
        margen = MAX_BYTES - self.bytes
        filas.append(f"  margen libre: {margen} bytes" if margen >= 0
                     else f"  *** SE PASA POR {-margen} bytes ***")
        return "\n".join(filas)


def decodificar(datos: bytes, esquema: Esquema) -> dict:
    # La red puede rellenar el mensaje hasta el tamaño del slot; los bits
    # sobrantes del final simplemente no se leen.
    lector = LectorBits(datos)
    salida = {}
    for c in esquema.campos:
        if c.escalado:
            salida[c.nombre] = lector.leer_escalado(c.bits, c.minimo, c.maximo)
        else:
            salida[c.nombre] = lector.leer(c.bits) + c.epoca
    return salida


# --- Esquema de ejemplo -------------------------------------------------------
# Sustituir por los campos reales del logger cuando se sepan. Está pensado para
# mostrar las tres técnicas: enteros crudos, enteros con época, y escalado.

EPOCA_2020 = 1577836800  # 2020-01-01T00:00:00Z

ESQUEMA_EJEMPLO = Esquema(
    "ejemplo-logger",
    [
        Campo("secuencia", 8),
        # 30 bits de segundos desde 2020 cubren ~34 años. Un uint32 crudo
        # gastaría 32 bits para cubrir hasta 2106, que no sirve de nada.
        Campo("tiempo", 30, epoca=EPOCA_2020),
        Campo("temperatura", 11, -40.0, 85.0, " C"),
        Campo("humedad", 10, 0.0, 100.0, " %"),
        Campo("presion", 13, 300.0, 1100.0, " hPa"),
        Campo("bateria", 8, 2000.0, 3600.0, " mV"),
        Campo("estado", 4),
    ],
)


def main(argv):
    if len(argv) < 2:
        print(ESQUEMA_EJEMPLO.resumen())
        print("\nUso: python3 payload.py <hex>")
        return 0
    for hx in argv[1:]:
        limpio = "".join(c for c in hx if c in "0123456789abcdefABCDEF")
        datos = bytes.fromhex(limpio[: len(limpio) // 2 * 2])
        try:
            d = decodificar(datos, ESQUEMA_EJEMPLO)
        except ValueError as e:
            print(f"{hx}: ERROR {e}")
            continue
        fecha = datetime.fromtimestamp(d["tiempo"], timezone.utc).isoformat()
        print(
            f"sec={d['secuencia']:<4} {fecha}  "
            f"T={d['temperatura']:.1f}C  H={d['humedad']:.1f}%  "
            f"P={d['presion']:.1f}hPa  bat={d['bateria']:.0f}mV  "
            f"estado=0b{d['estado']:04b}"
        )
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv))
