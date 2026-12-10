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

import math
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

    def leer_log(self, bits: int, minimo: float, maximo: float) -> float:
        """Inversa de payload_put_log(). El crudo 0 significa cero exacto."""
        niveles = (1 << bits) - 1
        crudo = self.leer(bits)
        if crudo == 0:
            return 0.0
        return minimo * (maximo / minimo) ** ((crudo - 1) / (niveles - 1))


@dataclass(frozen=True)
class Campo:
    nombre: str
    bits: int
    minimo: float | None = None   # si está, el campo es escalado
    maximo: float | None = None
    unidad: str = ""
    # Desplazamiento para timestamps compactos: valor_real = crudo + epoca
    epoca: int = 0
    # "lineal" (por defecto) o "log". En log el crudo 0 es el cero exacto.
    escala: str = "lineal"

    @property
    def escalado(self) -> bool:
        return self.minimo is not None and self.maximo is not None

    @property
    def es_log(self) -> bool:
        return self.escalado and self.escala == "log"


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
            if c.es_log:
                niveles = (1 << c.bits) - 1
                factor = (c.maximo / c.minimo) ** (1 / (niveles - 1))
                paso = f"  log, paso {(factor - 1) * 100:.2f}% + cero exacto"
            elif c.escalado:
                paso = f"  paso {(c.maximo - c.minimo) / ((1 << c.bits) - 1):.4g}{c.unidad}"
            filas.append(f"  {c.nombre:<18} {c.bits:>2} bits{rango}{paso}")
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
        if c.es_log:
            salida[c.nombre] = lector.leer_log(c.bits, c.minimo, c.maximo)
        elif c.escalado:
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


# --- Esquema de lluvia -------------------------------------------------------
# Resumen de evento, no muestreo. Con 4-6 pasos satelitales por día no se puede
# mandar una muestra cada 10 min: cada mensaje describe TODO lo que pasó desde
# el anterior.
#
# Decisión de robustez: `acumulado_total` es un contador acumulativo, no un
# delta. Si se pierde un mensaje, el siguiente sigue trayendo el total correcto
# y el dato se auto-repara. Con deltas, un mensaje perdido es lluvia perdida
# para siempre. `lluvia_periodo` va igual porque es barato y sirve de control.

# Tipos de precipitación vistos en el período (máscara de bits).
TIPOS_PRECIPITACION = {
    0b000001: "llovizna",
    0b000010: "lluvia",
    0b000100: "nieve",
    0b001000: "granizo",
    0b010000: "hielo",
    0b100000: "mixto",
}

ESQUEMA_LLUVIA = Esquema(
    "lluvia",
    [
        Campo("secuencia", 8),
        Campo("tiempo", 30, epoca=EPOCA_2020),
        # Contador acumulativo: sobrevive a mensajes perdidos.
        Campo("acumulado_total", 18, 0.0, 26214.3, " mm"),
        Campo("lluvia_periodo", 12, 0.0, 409.5, " mm"),
        # Intensidad en log: una llovizna de 0.2 mm/h importa tanto como un
        # chaparrón de 100, y en lineal la llovizna se perdería en el ruido.
        Campo("intensidad_pico", 10, 0.1, 300.0, " mm/h", escala="log"),
        Campo("intensidad_media", 10, 0.1, 300.0, " mm/h", escala="log"),
        # Código WMO tabla 4680 (0-99): el estándar que usan los disdrómetros
        # para reportar tipo de precipitación. Entra en 7 bits.
        Campo("tipo_wmo", 7),
        Campo("tipos_vistos", 6),
        Campo("minutos_lluvia", 10),
        Campo("bateria", 8, 2000.0, 3600.0, " mV"),
    ],
)


def describir_tipos(mascara: int) -> str:
    vistos = [n for bit, n in TIPOS_PRECIPITACION.items() if mascara & bit]
    return "+".join(vistos) if vistos else "sin precipitacion"


def main(argv):
    if len(argv) < 2:
        print(ESQUEMA_LLUVIA.resumen())
        print("\nUso: python3 payload.py <hex>")
        return 0
    for hx in argv[1:]:
        limpio = "".join(c for c in hx if c in "0123456789abcdefABCDEF")
        datos = bytes.fromhex(limpio[: len(limpio) // 2 * 2])
        try:
            d = decodificar(datos, ESQUEMA_LLUVIA)
        except ValueError as e:
            print(f"{hx}: ERROR {e}")
            continue
        fecha = datetime.fromtimestamp(d["tiempo"], timezone.utc).isoformat()
        print(f"sec={d['secuencia']}  {fecha}")
        print(f"  acumulado total : {d['acumulado_total']:.1f} mm")
        print(f"  lluvia periodo  : {d['lluvia_periodo']:.1f} mm "
              f"en {int(d['minutos_lluvia'])} min")
        print(f"  intensidad pico : {d['intensidad_pico']:.2f} mm/h")
        print(f"  intensidad media: {d['intensidad_media']:.2f} mm/h")
        print(f"  tipo WMO 4680   : {int(d['tipo_wmo'])}")
        print(f"  tipos vistos    : {describir_tipos(int(d['tipos_vistos']))}")
        print(f"  bateria         : {d['bateria']:.0f} mV")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv))
