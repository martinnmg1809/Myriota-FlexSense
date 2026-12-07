#!/usr/bin/env bash
# Reconstruye el entorno de trabajo del FlexSense desde cero.
# Idempotente: se puede correr varias veces sin romper nada.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"

echo "==> 1/4  Clonando SDKs de upstream (si faltan)"
[ -d Flex-SDK ] || git clone --depth 1 https://github.com/Myriota/Flex-SDK.git
[ -d Flex-Reference-Applications ] || \
  git clone --depth 1 https://github.com/Myriota/Flex-Reference-Applications.git

echo "==> 2/4  Enlazando el firmware dentro del SDK"
# El firmware vive en firmware/main.c (versionado acá) y se enlaza dentro del clon
# del SDK, que NO se versiona. Un solo archivo real: no hay copias que divergir.
if [ ! -e Flex-SDK/src/main.c.orig-sdk ] && [ -f Flex-SDK/src/main.c ] && \
   [ ! -L Flex-SDK/src/main.c ]; then
  cp Flex-SDK/src/main.c Flex-SDK/src/main.c.orig-sdk
  echo "    plantilla original guardada en Flex-SDK/src/main.c.orig-sdk"
fi
ln -sfn ../../firmware/main.c Flex-SDK/src/main.c
echo "    Flex-SDK/src/main.c -> ../../firmware/main.c"

echo "==> 3/4  Entorno Python (meson, ninja, pyserial)"
cd Flex-SDK
[ -d .venv ] || python3 -m venv .venv
./.venv/bin/pip install -q --upgrade pip
./.venv/bin/pip install -q meson ninja -r requirements.txt
cd "$RAIZ"

echo "==> 4/4  Listo"
cat <<'FIN'

Falta un paso que necesita tus credenciales de Device Manager:

    cd Flex-SDK && source .venv/bin/activate && python scripts/download_binaries.py

Y después:

    meson setup --cross-file ./flex-crossfile.ini -Dexamples=false build
    meson compile -C build

Ver PASOS.md para el flujo completo de flasheo y verificación.
FIN
