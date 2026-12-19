#!/usr/bin/env bash
# Carga el firmware al FlexSense por USB-C.
#
#   ./flashear.sh              solo la aplicacion de usuario (lo habitual)
#   ./flashear.sh --sistema    system image + aplicacion (primera vez / SDK nuevo)
#   ./flashear.sh --info       lee ID y codigo de registro, no flashea nada
#
# Cada operacion pide reconectar el USB: el bootloader solo se puede capturar
# durante el arranque del modulo.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SDK="$RAIZ/Flex-SDK"
export PATH="$SDK/.venv/bin:$PATH"

APP="$SDK/build/user_application.with_network_info.bin"
SYSIMG=$(ls "$SDK"/subprojects/libflex/system_image/system_image-*.bin 2>/dev/null | head -1)

cd "$SDK"

if [ "${1:-}" = "--info" ]; then
  # Los flags de lectura son excluyentes: -i hace sys.exit(0) y -c nunca corre.
  # Por eso se usa -l, que imprime ID y codigo de registro juntos en el banner.
  echo "Escuchando el arranque (Ctrl+C para cortar). Reconectá el USB:"
  exec ./scripts/updater.py -l
fi

[ -f "$APP" ] || { echo "ERROR: falta $APP — corré ./compilar.sh" >&2; exit 1; }

if [ "${1:-}" = "--sistema" ]; then
  [ -n "$SYSIMG" ] || { echo "ERROR: no hay system image — corré ./preparar.sh" >&2; exit 1; }
  echo "==> Paso 1/2: system image ($(basename "$SYSIMG"))"
  echo "    Reconectá el USB cuando lo pida."
  ./scripts/updater.py -f "$SYSIMG"
  echo
  echo "==> Paso 2/2: aplicacion de usuario"
  echo "    OBLIGATORIO despues del system image: lo sobrescribe."
fi

echo "    Reconectá el USB cuando lo pida."
./scripts/updater.py -m "$APP" -s

cat <<'FIN'

Listo. Para ver que hace el modulo:

    source Flex-SDK/.venv/bin/activate && python3 capturar.py

Recordá que el FlexSense arranca en soft off: hay que apretar el boton
fisico una vez para que corra la aplicacion.
FIN
