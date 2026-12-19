#!/usr/bin/env bash
# Compila el firmware del FlexSense y reporta cuanto flash y RAM quedan.
#
#   ./compilar.sh            build normal (para usar en campo)
#   ./compilar.sh --interior build con skip_gnss, para probar codigo adentro
#   ./compilar.sh --limpio   borra el build y empieza de cero
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SDK="$RAIZ/Flex-SDK"
TOOLCHAIN=/opt/gcc-arm-13_2_1

# El toolchain de ARM va PRIMERO en el PATH. Con el de la distro el firmware
# no entra en los 38 kB de flash, aunque ambos reporten la misma version.
export PATH="$TOOLCHAIN/bin:$SDK/.venv/bin:$PATH"

DIR=build
OPCIONES=()
for arg in "$@"; do
  case "$arg" in
    --interior) DIR=build-interior; OPCIONES+=(-Dskip_gnss=true) ;;
    --limpio)   rm -rf "$SDK/build" "$SDK/build-interior"; echo "builds borrados" ;;
    *) echo "opcion desconocida: $arg" >&2; exit 2 ;;
  esac
done

if [ ! -x "$TOOLCHAIN/bin/arm-none-eabi-gcc" ]; then
  echo "ERROR: falta el toolchain de ARM en $TOOLCHAIN" >&2
  echo "Corré ./preparar.sh" >&2
  exit 1
fi

cd "$SDK"
[ -d "$DIR" ] || meson setup --cross-file ./flex-crossfile.ini -Dexamples=false \
                   "${OPCIONES[@]}" "$DIR" >/dev/null
meson compile -C "$DIR" 2>&1 | grep -vE '^INFO:' || true

ELF="$DIR/user_application.elf"
[ -f "$ELF" ] || { echo "ERROR: no se genero el ELF" >&2; exit 1; }

echo
python3 - "$TOOLCHAIN" "$ELF" <<'PY'
import subprocess, sys
tc, elf = sys.argv[1], sys.argv[2]
f = subprocess.run([f"{tc}/bin/arm-none-eabi-size", elf],
                   capture_output=True, text=True).stdout.splitlines()[1].split()
text, data, bss = int(f[0]), int(f[1]), int(f[2])
flash, ram = text + data, data + bss
FLASH_MAX, RAM_MAX = 38 * 1024, 4 * 1024
def barra(u, t):
    n = int(u / t * 30)
    return "#" * n + "." * (30 - n)
print(f"  FLASH  [{barra(flash,FLASH_MAX)}] {flash:6d} / {FLASH_MAX} B  "
      f"{flash/FLASH_MAX*100:5.1f}%   libre {FLASH_MAX-flash} B")
print(f"  RAM    [{barra(ram,RAM_MAX)}] {ram:6d} / {RAM_MAX} B  "
      f"{ram/RAM_MAX*100:5.1f}%   libre {RAM_MAX-ram} B")
if flash > FLASH_MAX * 0.9:
    print("\n  AVISO: queda poco flash. Si agregas codigo puede dejar de entrar.")
    print("  Lo mas caro suele ser printf con floats y los strings de formato.")
PY

echo
echo "  Binarios en $SDK/$DIR/:"
echo "    user_application.with_network_info.bin   <- esta se flashea por CLI"
echo "    user_application.no_network_info.bin     <- esta va por la app FlexAssist"
echo
echo "  Para flashear:  ./flashear.sh"
