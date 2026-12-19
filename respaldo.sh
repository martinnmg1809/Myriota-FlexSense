#!/usr/bin/env bash
# Respalda lo que NO esta en git y es costoso de volver a conseguir.
#
# Git ya versiona el codigo y la documentacion. Lo que este script guarda es lo
# otro: los binarios del SDK (requieren credenciales de Device Manager), los
# datos del modulo fisico, los logs de campo y los Access Times.
#
#   ./respaldo.sh                crea un respaldo con fecha
#   ./respaldo.sh --restaurar X  restaura desde el archivo X
#   ./respaldo.sh --listar       muestra los respaldos existentes
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"
DESTINO="$HOME/respaldos-myriota"

# Rutas valiosas que git NO versiona.
RUTAS=(
  "Flex-SDK/subprojects/libflex/lib"
  "Flex-SDK/subprojects/libflex/system_image"
  "DISPOSITIVO.md"
  "datos"
  "registros"
)

case "${1:-}" in
  --listar)
    ls -lh "$DESTINO"/*.tar.gz 2>/dev/null || echo "No hay respaldos en $DESTINO"
    exit 0 ;;
  --restaurar)
    ARCHIVO="${2:?Falta el archivo. Usá: ./respaldo.sh --restaurar <archivo.tar.gz>}"
    [ -f "$ARCHIVO" ] || { echo "No existe: $ARCHIVO" >&2; exit 1; }
    echo "Contenido del respaldo:"
    tar tzf "$ARCHIVO" | head -20
    echo
    read -rp "Restaurar sobre $RAIZ? Sobrescribe archivos existentes. [s/N] " r
    [ "$r" = "s" ] || { echo "Cancelado."; exit 0; }
    tar xzf "$ARCHIVO" -C "$RAIZ"
    echo "Restaurado."
    exit 0 ;;
esac

mkdir -p "$DESTINO"
ARCHIVO="$DESTINO/myriota-$(date +%Y%m%d-%H%M%S).tar.gz"

PRESENTES=()
for r in "${RUTAS[@]}"; do
  [ -e "$r" ] && PRESENTES+=("$r") || echo "  (no existe, se omite: $r)"
done

[ ${#PRESENTES[@]} -gt 0 ] || { echo "No hay nada que respaldar."; exit 1; }

tar czf "$ARCHIVO" "${PRESENTES[@]}"
echo "Respaldo creado: $ARCHIVO ($(du -h "$ARCHIVO" | cut -f1))"
echo
echo "Incluye:"
for r in "${PRESENTES[@]}"; do echo "  $r"; done
echo
echo "El codigo y la documentacion NO van aca: ya estan en git."
