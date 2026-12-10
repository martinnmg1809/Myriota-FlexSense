#!/usr/bin/env python3
"""Captura la salida serie del FlexSense a un archivo, con reconexión automática.

Por qué no usar `updater.py -l`: ese es un volcado en vivo sin reconexión. Cuando
el módulo se resetea o entra en sleep el puerto CDC desaparece, el script muere y
perdés el resto de la sesión. Afuera, esperando un fix GNSS o un paso satelital,
eso es justo lo que no querés.

Esto abre el puerto directamente (115200 8N1, como indica el manual de Myriota),
timestampea cada línea, la guarda y la muestra, y reabre el puerto solo cuando el
módulo se va y vuelve.

    python3 capturar.py                  # captura hasta Ctrl+C
    python3 capturar.py -p /dev/ttyACM0  # puerto explícito
    python3 capturar.py --resumen L.log  # analiza un log ya capturado
"""

import argparse
import glob
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BAUDRATE = 115200
DIR_REGISTROS = Path(__file__).resolve().parent / "registros"

# Eventos que valen la pena marcar al vuelo para no leer todo el log.
EVENTOS = [
    (re.compile(r"GNSS Fix Failed", re.I),          "!!", "fix GNSS FALLÓ"),
    (re.compile(r"GNSS Fix", re.I),                 ">>", "intento de fix GNSS"),
    (re.compile(r"Lat|Lon|Latitude|Longitude", re.I), "**", "posición"),
    (re.compile(r"Module ID", re.I),                "··", "identidad"),
    (re.compile(r"System Image|Flex SDK|BLE FW", re.I), "··", "versiones"),
    (re.compile(r"schedul|queue|message", re.I),    "**", "cola de mensajes"),
    (re.compile(r"error|fail|invalid", re.I),       "!!", "error"),
]


def marcar(linea: str):
    for patron, marca, etiqueta in EVENTOS:
        if patron.search(linea):
            return marca, etiqueta
    return "  ", None


def detectar_puerto() -> str | None:
    for patron in ("/dev/ttyACM*", "/dev/ttyUSB*"):
        encontrados = sorted(glob.glob(patron))
        if encontrados:
            return encontrados[0]
    return None


def capturar(puerto_fijo: str | None) -> int:
    try:
        import serial
    except ImportError:
        print("Falta pyserial. Activá el venv:", file=sys.stderr)
        print("  source Flex-SDK/.venv/bin/activate", file=sys.stderr)
        return 1

    DIR_REGISTROS.mkdir(exist_ok=True)
    inicio = datetime.now()
    destino = DIR_REGISTROS / f"campo-{inicio:%Y%m%d-%H%M%S}.log"

    print(f"Guardando en: {destino}")
    print(f"Puerto: {puerto_fijo or 'autodetectar'} @ {BAUDRATE} 8N1")
    print("Ctrl+C para terminar.\n")

    lineas = 0
    reconexiones = 0
    esperando = False

    with open(destino, "w", buffering=1) as log:
        log.write(f"# captura iniciada {inicio.isoformat()}\n")
        try:
            while True:
                puerto = puerto_fijo or detectar_puerto()
                if puerto is None:
                    if not esperando:
                        print("  ... esperando que aparezca el puerto "
                              "(conectá el USB / apretá el botón)")
                        esperando = True
                    time.sleep(1.0)
                    continue

                try:
                    con = serial.Serial(puerto, BAUDRATE, timeout=1)
                except (OSError, serial.SerialException):
                    time.sleep(1.0)
                    continue

                esperando = False
                marca_t = datetime.now(timezone.utc).isoformat(timespec="seconds")
                aviso = f"--- puerto {puerto} abierto {marca_t} ---"
                print(aviso)
                log.write(aviso + "\n")
                if lineas:
                    reconexiones += 1

                try:
                    with con:
                        while True:
                            crudo = con.readline()
                            if not crudo:
                                continue
                            texto = crudo.decode("utf-8", errors="replace").rstrip("\r\n")
                            if not texto.strip():
                                continue
                            t = datetime.now(timezone.utc).isoformat(timespec="seconds")
                            marca, _ = marcar(texto)
                            print(f"{marca} {t}  {texto}")
                            log.write(f"{t}\t{texto}\n")
                            lineas += 1
                except (OSError, serial.SerialException):
                    aviso = "--- puerto perdido, reintentando ---"
                    print(aviso)
                    log.write(aviso + "\n")
                    time.sleep(1.0)

        except KeyboardInterrupt:
            print("\n\nCaptura terminada.")

        log.write(f"# captura terminada {datetime.now().isoformat()}\n")

    print(f"  {lineas} líneas, {reconexiones} reconexiones")
    print(f"  {destino}")
    if lineas:
        print()
        resumir(destino)
    return 0


def resumir(ruta: Path) -> int:
    if not ruta.exists():
        print(f"No existe: {ruta}", file=sys.stderr)
        return 1

    texto = ruta.read_text(errors="replace")
    lineas = [l for l in texto.splitlines() if l and not l.startswith("#")]

    print(f"=== Resumen de {ruta.name} ===")
    print(f"Líneas capturadas: {len(lineas)}")

    def buscar(patron, etiqueta):
        hits = [l for l in lineas if re.search(patron, l, re.I)]
        if hits:
            print(f"\n{etiqueta} ({len(hits)}):")
            for h in hits[:6]:
                print(f"  {h}")
            if len(hits) > 6:
                print(f"  ... y {len(hits) - 6} más")
        return hits

    buscar(r"Module ID|System Image|Flex SDK|BLE FW|Registration", "Identidad y versiones")
    fallos = buscar(r"GNSS Fix Failed", "Fix GNSS fallido")
    intentos = [l for l in lineas if re.search(r"GNSS Fix", l, re.I)]
    exitos = [l for l in intentos if not re.search(r"Failed", l, re.I)]
    buscar(r"Lat|Lon|Latitude|Longitude", "Posición")
    buscar(r"schedul|queue|message", "Mensajes")
    buscar(r"error|fail|invalid", "Errores")

    print("\n--- veredicto ---")
    if not intentos:
        print("  El módulo no intentó un fix GNSS. ¿Llegó a arrancar la aplicación?")
    elif fallos and len(exitos) <= len(fallos):
        print(f"  {len(fallos)} fix(es) fallidos. Si fue afuera con cielo despejado y")
        print("  esperaste 2+ minutos, el problema no es la ubicación.")
    else:
        print("  Hubo intentos de fix GNSS sin fallo registrado. Buena señal:")
        print("  buscá la posición y el timestamp en las líneas de arriba.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-p", "--puerto", help="puerto serie (default: autodetectar)")
    ap.add_argument("--resumen", metavar="LOG", help="analiza un log ya capturado")
    args = ap.parse_args()
    if args.resumen:
        return resumir(Path(args.resumen))
    return capturar(args.puerto)


if __name__ == "__main__":
    sys.exit(main())
