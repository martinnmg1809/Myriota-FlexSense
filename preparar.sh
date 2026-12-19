#!/usr/bin/env bash
# Deja el entorno listo para compilar firmware del Myriota FlexSense.
#
# Idempotente: se puede correr todas las veces que quieras. No pide nada
# interactivo salvo el sudo del toolchain (y avisa antes).
#
#   ./preparar.sh            instala todo lo que falte
#   ./preparar.sh --revisar  solo diagnostica, no instala nada
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"

TOOLCHAIN=/opt/gcc-arm-13_2_1
SOLO_REVISAR=0
[ "${1:-}" = "--revisar" ] && SOLO_REVISAR=1

ok()    { printf '  \033[32mOK\033[0m    %s\n' "$1"; }
falta() { printf '  \033[33mFALTA\033[0m %s\n' "$1"; }
mal()   { printf '  \033[31mMAL\033[0m   %s\n' "$1"; }
paso()  { printf '\n\033[1m==> %s\033[0m\n' "$1"; }

PROBLEMAS=0

# --- 1. Clones de upstream --------------------------------------------------
paso "1/6  SDKs de Myriota"
for repo in Flex-SDK Flex-Reference-Applications; do
  if [ -d "$repo/.git" ]; then
    ok "$repo ya clonado"
  elif [ $SOLO_REVISAR = 1 ]; then
    falta "$repo"; PROBLEMAS=$((PROBLEMAS+1))
  else
    echo "  clonando $repo..."
    git clone --depth 1 "https://github.com/Myriota/$repo.git" && ok "$repo clonado"
  fi
done

# --- 2. Toolchain ARM -------------------------------------------------------
# IMPORTANTE: tiene que ser el toolchain oficial de ARM, no el de la distro.
# Ambos reportan 13.2.1, pero el de Ubuntu genera codigo mas grande y el
# firmware NO ENTRA en los 38 kB de flash del FlexSense (se pasa por ~1-2 kB,
# incluso con la plantilla vacia del SDK). Verificado en este proyecto.
paso "2/6  Toolchain ARM (debe ser el de ARM, no el de la distro)"
if [ -x "$TOOLCHAIN/bin/arm-none-eabi-gcc" ]; then
  ok "$TOOLCHAIN ($($TOOLCHAIN/bin/arm-none-eabi-gcc -dumpversion))"
elif [ $SOLO_REVISAR = 1 ]; then
  falta "$TOOLCHAIN — corré: sudo ./Flex-SDK/scripts/install_arm_toolchain.sh"
  PROBLEMAS=$((PROBLEMAS+1))
else
  echo "  Instalando el toolchain en $TOOLCHAIN (pide sudo)..."
  if sudo ./Flex-SDK/scripts/install_arm_toolchain.sh; then
    ok "toolchain instalado"
  else
    mal "fallo la instalacion del toolchain"; PROBLEMAS=$((PROBLEMAS+1))
  fi
fi

# --- 3. Firmware enlazado dentro del SDK ------------------------------------
# El firmware vive en firmware/ (versionado) y se enlaza dentro del clon del
# SDK (no versionado). Un solo archivo real: no hay copias que divergir.
paso "3/6  Enlazar el firmware dentro del SDK"
if [ -f Flex-SDK/src/main.c ] && [ ! -L Flex-SDK/src/main.c ] \
   && [ ! -e Flex-SDK/src/main.c.orig-sdk ]; then
  cp Flex-SDK/src/main.c Flex-SDK/src/main.c.orig-sdk
  echo "  plantilla original guardada en Flex-SDK/src/main.c.orig-sdk"
fi
if [ $SOLO_REVISAR = 1 ]; then
  [ -L Flex-SDK/src/main.c ] && ok "symlink presente" \
    || { falta "symlink Flex-SDK/src/main.c"; PROBLEMAS=$((PROBLEMAS+1)); }
else
  ln -sfn ../../firmware/main.c Flex-SDK/src/main.c
  ok "Flex-SDK/src/main.c -> ../../firmware/main.c"
fi

# --- 4. Entorno Python ------------------------------------------------------
paso "4/6  Entorno Python (meson, ninja, pyserial)"
if [ -d Flex-SDK/.venv ] && [ -x Flex-SDK/.venv/bin/meson ]; then
  ok "venv listo ($(Flex-SDK/.venv/bin/meson --version))"
elif [ $SOLO_REVISAR = 1 ]; then
  falta "Flex-SDK/.venv"; PROBLEMAS=$((PROBLEMAS+1))
else
  ( cd Flex-SDK \
    && { [ -d .venv ] || python3 -m venv .venv; } \
    && ./.venv/bin/pip install -q --upgrade pip \
    && ./.venv/bin/pip install -q meson ninja -r requirements.txt ) \
    && ok "venv preparado"
fi

# --- 5. Binarios del SDK (requieren credenciales) ---------------------------
# El Flex-SDK NO publica estos dos archivos en GitHub: hay que bajarlos
# autenticado contra Device Manager. Son los unicos que no podemos automatizar.
paso "5/6  Binarios del SDK (libflex + system image)"
LIBFLEX=Flex-SDK/subprojects/libflex/lib/libflex-v1.8.0.a
SYSIMG=Flex-SDK/subprojects/libflex/system_image/system_image-2.2.0-FlexSense.bin
if [ -f "$LIBFLEX" ] && [ -f "$SYSIMG" ]; then
  ok "libflex-v1.8.0.a      ($(stat -c%s "$LIBFLEX") B)"
  ok "system_image-2.2.0    ($(stat -c%s "$SYSIMG") B)"
else
  falta "faltan los binarios del SDK"
  cat <<'AYUDA'
        Requieren credenciales de Myriota Device Manager:

          cd Flex-SDK && source .venv/bin/activate
          python scripts/download_binaries.py

        Si la cuenta no es tuya, ver PEDIDOS_PROFESOR.md: alguien con acceso
        corre ese comando una vez y te pasa los dos archivos. Van en:
          Flex-SDK/subprojects/libflex/lib/
          Flex-SDK/subprojects/libflex/system_image/
AYUDA
  PROBLEMAS=$((PROBLEMAS+1))
fi

# --- 6. Resultado -----------------------------------------------------------
paso "6/6  Resultado"
if [ $PROBLEMAS -eq 0 ]; then
  ok "todo listo"
  cat <<'FIN'

  Para compilar:
      ./compilar.sh

  Para verificar que todo funciona de punta a punta:
      ./verificar.sh

  El tutorial completo esta en TUTORIAL.md
FIN
else
  echo
  echo "  $PROBLEMAS cosa(s) pendientes (ver arriba)."
  [ $SOLO_REVISAR = 1 ] && echo "  Corré ./preparar.sh sin --revisar para instalar lo que falte."
fi
exit $PROBLEMAS
