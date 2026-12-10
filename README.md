# Prueba de transmisión satelital — Myriota FlexSense

Test mínimo para verificar que un módulo **Myriota FlexSense** encola y transmite
mensajes direct-to-orbit.

Sucesor de [`Modulo-Myriota`](https://github.com/martinnmg1809/Modulo-Myriota), que usaba
un **Myriota UltraLite** detrás de un ESP32 con comandos AT. El FlexSense es un
dispositivo autónomo: el código corre adentro y se escribe en C contra el Flex-SDK.

## Contenido

| Ruta | Qué es |
|---|---|
| `firmware/main.c` | el firmware de prueba — **fuente de verdad** |
| `decodificar.py` | decodifica el payload de 8 bytes de la prueba de transmisión |
| `payload.py` / `firmware/payload.h` | empaquetado a nivel de bit para entrar en 20 bytes |
| `test_payload.py` | verifica que el empaquetador en C y el decodificador en Python coincidan |
| `capturar.py` | captura la salida serie a archivo, con reconexión automática |
| `pasos.py` | lee los Access Times y dice cuándo salir |
| `SALIDA_CAMPO.md` | checklist de la prueba de campo |
| `PEDIDOS_PROFESOR.md` | qué pedirle al dueño de la cuenta de Device Manager |
| `preparar.sh` | reconstruye el entorno (clona SDKs, venv, enlaza el firmware) |
| `PASOS.md` | guía completa: build, flasheo, verificación y troubleshooting |
| `CONEXIONES.md` | pinout del cable de 14 hilos y la integración con el logger CR350 |
| `cr350/servidor_modbus.cr1x` | CRBasic para el CR350 como servidor Modbus (sin probar) |
| `docs/diagramas/` | diagramas de cableado extraídos del manual oficial |
| `DISPOSITIVO.md` | ID, registration code y versiones del módulo — **no versionado** |

Los clones de upstream (`Flex-SDK/`, `Flex-Reference-Applications/`) no se versionan:
los recupera `preparar.sh`.

## Por qué el firmware vive fuera del SDK

En el proyecto anterior el firmware vivía dentro de un árbol ajeno y **se perdió**:
`firmware/main.cpp` quedó commiteado en 0 bytes y nunca se recuperó.

Acá `firmware/main.c` es un archivo real versionado en este repo, y
`Flex-SDK/src/main.c` es un **symlink** que apunta a él. El SDK compila a través del
enlace, pero el código es nuestro y sobrevive a cualquier `rm -rf Flex-SDK`.
Un solo archivo real: no hay copias que puedan divergir.

## Puesta en marcha

```bash
./preparar.sh
```

Después hacen falta dos binarios que el SDK no publica en GitHub
(`libflex-v1.8.0.a` y `system_image-2.2.0-FlexSense.bin`). Se bajan con credenciales
de Device Manager, que administra el profesor — ver [PEDIDOS_PROFESOR.md](PEDIDOS_PROFESOR.md):

```bash
cd Flex-SDK && source .venv/bin/activate && python scripts/download_binaries.py
```

Y el build:

```bash
meson setup --cross-file ./flex-crossfile.ini -Dexamples=false build && meson compile -C build
```

El flasheo y la verificación están en [PASOS.md](PASOS.md).

## Qué hace el firmware

Cada 15 minutos arma un payload binario de 8 bytes y lo encola para transmisión:

| Bytes | Campo | Tipo |
|---|---|---|
| 0-1 | secuencia | `uint16` |
| 2-5 | tiempo Unix (reloj GNSS) | `uint32` |
| 6-7 | batería en mV (0 = alimentación externa) | `uint16` |

Persiste la cola con `FLEX_MessageSave()` para que sobreviva resets, imprime el estado
de cada mensaje por serie (115200 8N1) y parpadea el LED verde en cada encolado.

**Encolar no es transmitir.** El mensaje queda `PENDIENTE` y sale cuando pasa un
satélite. Para Santiago son ~26 pasos por día: `python3 pasos.py` los lista.

> Requiere **Flex SDK ≥ 2.6.0**: usa `FLEX_MessageQueueStatus()`, `FLEX_MessageSlotsMax()`
> y el message ID que devuelve `FLEX_MessageSchedule()`. Ver la advertencia sobre el
> system image en `PASOS.md`.
