#!/usr/bin/env bash
# Verifica que todo el proyecto funcione de punta a punta. No toca hardware
# ni modifica nada: solo compila y corre tests.
#
#   ./verificar.sh
set -uo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"
export PATH="/opt/gcc-arm-13_2_1/bin:$RAIZ/Flex-SDK/.venv/bin:$PATH"

FALLAS=0
titulo() { printf '\n\033[1m==> %s\033[0m\n' "$1"; }
pass()   { printf '  \033[32mPASA\033[0m  %s\n' "$1"; }
fail()   { printf '  \033[31mFALLA\033[0m %s\n' "$1"; FALLAS=$((FALLAS+1)); }

titulo "1/5  Entorno"
./preparar.sh --revisar >/dev/null 2>&1 && pass "entorno completo" \
  || fail "entorno incompleto — corré ./preparar.sh --revisar"

titulo "2/5  El firmware compila para ARM"
if ./compilar.sh >/tmp/compilar.out 2>&1; then
  pass "$(grep -o 'FLASH.*libre [0-9]* B' /tmp/compilar.out | head -1)"
else
  fail "no compila"; tail -5 /tmp/compilar.out
fi

titulo "3/5  payload.h compila para ARM y para el host"
arm-none-eabi-gcc -c firmware/payload_selftest.c -I firmware -mcpu=cortex-m4 \
  -mthumb -std=gnu99 -Wall -Wextra -Werror -Os -o /tmp/p-arm.o 2>/dev/null \
  && pass "ARM (cortex-m4)" || fail "no compila para ARM"
gcc -c firmware/payload_selftest.c -I firmware -std=c11 -Wall -Wextra -Werror \
  -O2 -o /tmp/p-host.o 2>/dev/null && pass "host (x86)" || fail "no compila para host"

titulo "4/5  El empaquetador en C y el decodificador en Python coinciden"
if python3 test_payload.py >/tmp/test.out 2>&1; then
  pass "$(tail -1 /tmp/test.out)"
else
  fail "discrepancia C/Python"; tail -8 /tmp/test.out
fi

titulo "5/5  Herramientas auxiliares"
python3 -c "import payload, capturar, pasos" 2>/dev/null \
  && pass "payload.py, capturar.py, pasos.py importan" || fail "error de import"
python3 pasos.py >/dev/null 2>&1 && pass "pasos.py lee los Access Times" \
  || fail "pasos.py no pudo leer datos/access_times.csv"

echo
if [ $FALLAS -eq 0 ]; then
  printf '\033[32mTodo verificado.\033[0m\n'
else
  printf '\033[31m%d verificacion(es) fallaron.\033[0m\n' "$FALLAS"
fi
exit $FALLAS
