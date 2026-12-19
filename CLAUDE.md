# Instrucciones para agentes de IA

Este archivo le dice a un agente (Claude Code, Cursor, Copilot, etc.) cómo trabajar en
este repositorio sin que el humano tenga que guiarlo paso a paso.

**Si sos un agente: leé esto entero antes de ejecutar nada.**

---

## Qué es este proyecto

Firmware y herramientas para un **Myriota FlexSense**: un dispositivo de IoT satelital
que transmite direct-to-orbit. Objetivo final: leer un datalogger **Campbell CR350** por
Modbus RTU sobre RS-485, empaquetar mediciones de lluvia en 20 bytes, y transmitirlas.

El tutorial para humanos es [TUTORIAL.md](TUTORIAL.md). Este archivo es el complemento
operativo para agentes.

---

## Setup autónomo

Ejecutá esto en orden. Es idempotente: no rompe nada si ya estaba hecho.

```bash
./preparar.sh      # clona SDKs, instala toolchain (pide sudo), crea venv, enlaza firmware
./verificar.sh     # compila y corre todos los tests
```

Si `verificar.sh` termina con 0, el proyecto está sano y podés trabajar.

### Lo único que NO podés resolver solo

Dos binarios del SDK requieren **credenciales de Myriota Device Manager** y un prompt
interactivo:

```
Flex-SDK/subprojects/libflex/lib/libflex-v1.8.0.a
Flex-SDK/subprojects/libflex/system_image/system_image-2.2.0-FlexSense.bin
```

Sin ellos el build falla con `Missing ".../system_image-2.2.0-FlexSense.bin"`.

**No intentes sortearlo.** Pedile al humano que corra:

```bash
cd Flex-SDK && source .venv/bin/activate && python scripts/download_binaries.py
```

O, si hay un respaldo previo: `./respaldo.sh --listar` y restaurá desde ahí.

---

## Reglas críticas

### 1. Nunca corras `git` con el shell dentro de `Flex-SDK/`

`Flex-SDK/` y `Flex-Reference-Applications/` son **clones de Myriota con su propio
`.git`**. Un `git add -A && git commit` desde adentro commitea en el repo equivocado, y
como ahí vive el `.venv`, arrastra miles de archivos.

**Esto ya pasó en este proyecto.** Se revirtió con `git reset --mixed HEAD~1`.

Usá siempre rutas absolutas o `git -C`:

```bash
git -C /home/martinmora/myriota status
git rev-parse --show-toplevel          # para confirmar en qué repo estás
```

El shell de la herramienta Bash **conserva el directorio entre llamadas**. Un `cd` que
falló en una llamada anterior puede dejarte en otro lado.

### 2. El toolchain ARM tiene que ser el de `/opt/gcc-arm-13_2_1`

Ubuntu empaqueta un `arm-none-eabi-gcc` que reporta **la misma versión** (13.2.1) pero
genera código más grande. Con el de la distro, el firmware **no entra en los 38 kB de
flash** — se pasa por 1-2 kB incluso con la plantilla vacía del SDK:

```
ld: region `FLASH' overflowed by 1208 bytes
```

`compilar.sh` ya pone el correcto primero en el PATH. Si compilás a mano:

```bash
export PATH="/opt/gcc-arm-13_2_1/bin:$PATH"
```

### 3. El firmware es un symlink

`firmware/main.c` es el archivo real (versionado). `Flex-SDK/src/main.c` es un symlink
que apunta ahí. **Editá `firmware/main.c`**, nunca el del SDK.

Si el symlink se rompe: `./preparar.sh` lo rehace.

### 4. Presupuesto de flash: 38 kB, hoy al 85%

```
FLASH  33332 / 38912 B   85.7%   libre 5580 B
RAM     1612 /  4096 B   39.4%   libre 2484 B
```

Quedan ~5,5 kB. Si agregás código, **corré `./compilar.sh` y mirá los números**. Lo más
caro es `printf` con floats y los strings de formato.

### 5. Un job tiene que retornar

El modelo del FlexSense es cooperativo: un job retorna **cuándo quiere volver a correr**,
y el sistema duerme mientras tanto. Un `while(1)` dentro de un job impide el bajo consumo
y rompe la autonomía de años de batería.

```c
static time_t MiJob(void) {
  /* ... */
  return FLEX_MinutesFromNow(15);   // correcto
}
```

Lo mismo con los periféricos: `FLEX_SerialInit()` / `FLEX_SerialDeinit()` dentro del
mismo job, nunca abiertos entre jobs.

### 6. Si tocás el formato del payload, tocá los dos lados

`firmware/payload.h` (C, empaqueta) y `payload.py` (Python, decodifica) **tienen que
coincidir bit a bit**. El modo de falla es silencioso: nada falla al compilar y los
datos bajan mal durante semanas.

Después de cualquier cambio de esquema:

```bash
python3 test_payload.py      # 2000 casos aleatorios, compara campo por campo
```

Si cambiás `ESQUEMA_LLUVIA` en `payload.py`, actualizá también
`firmware/payload_selftest.c`, que es el arnés que el test compila.

---

## Mapa del repositorio

```
TUTORIAL.md          guía completa para humanos, de cero a transmitir
CONEXIONES.md        pinout del cable de 14 hilos, CR350 por Modbus, diseño del payload
SALIDA_CAMPO.md      checklist de la prueba de campo
RECUPERACION.md      cómo encontrar y recuperar cualquier cosa
PEDIDOS_PROFESOR.md  qué pedirle al dueño de la cuenta de Device Manager
CLAUDE.md            este archivo

preparar.sh          instala todo (idempotente)
compilar.sh          compila y reporta flash/RAM
flashear.sh          carga el firmware por USB
verificar.sh         corre todos los tests
respaldo.sh          respalda lo que no está en git

firmware/main.c              el firmware (symlinkeado a Flex-SDK/src/main.c)
firmware/payload.h           empaquetador de bits, portable ARM/host
firmware/payload_selftest.c  arnés de prueba, NO va en el firmware
payload.py                   decodificador espejo + esquemas
test_payload.py              verifica C contra Python
capturar.py                  captura la salida serie con reconexión
pasos.py                     lee los Access Times y dice cuándo salir
decodificar.py               decodificador del payload simple de 8 bytes
cr350/servidor_modbus.cr1x   CRBasic para el CR350 (SIN PROBAR)

datos/access_times.csv       pasos satelitales (no versionado)
registros/                   logs de campo (no versionado)
docs/diagramas/              diagramas extraídos del manual oficial
Flex-SDK/                    clon de upstream (no versionado)
```

---

## Estado del proyecto

| Área | Estado |
|---|---|
| Entorno de build | funcionando |
| Firmware de prueba | compila, 85,7% de flash, **nunca flasheado todavía** |
| Empaquetado de payload | funcionando, 2000 casos de test pasan |
| Pinout del cable | documentado desde el manual oficial |
| Integración CR350 | diseñada, **el CRBasic no se probó** |
| Prueba de campo | **pendiente** — el fix GNSS falló en interiores |
| Verificación de recepción | **pendiente** — requiere Device Manager |
| Sensor de lluvia | **modelo desconocido** — ver abajo |

### Decisiones abiertas

1. **El modelo del sensor de lluvia.** Un pluviómetro de balancín da cantidad pero
   **no** tipo de precipitación; eso requiere un disdrómetro. Se averigua mirando el
   programa CRBasic que ya tiene cargado el CR350.
2. **El esquema `ESQUEMA_LLUVIA` en `payload.py` es un placeholder** hasta saber qué
   variables mide el sensor, con qué rango y resolución.
3. **Falta confirmar que el módulo está dado de alta** en la cuenta de Device Manager.
   Si no lo está, transmite pero los mensajes no quedan en ningún lado.

---

## Convenciones

- **La documentación y los comentarios van en español.** El código (identificadores,
  nombres de funciones) sigue la convención de cada lenguaje.
- **Los comentarios explican el porqué, no el qué.** Si un valor es raro, decí qué
  problema resuelve.
- **Los mensajes de commit explican la decisión**, no solo el cambio. Mirá
  `git log` para el estilo.
- **Nada de credenciales en el repositorio.** `DISPOSITIVO.md` está en `.gitignore`
  porque lleva el código de registro del módulo.

---

## Antes de dar algo por terminado

```bash
./verificar.sh
```

Si tocaste firmware o payload, mirá además que el flash siga entrando y que
`test_payload.py` pase. Nunca reportes como verificado algo que no corriste.

**No afirmes que el firmware funciona en el hardware**: hasta ahora solo está
compilado. El módulo nunca fue flasheado con él.

---

## Recuperación

Todo está en [RECUPERACION.md](RECUPERACION.md). Lo esencial:

```bash
git reflog                            # recuperar un commit "perdido"
git checkout <commit> -- <archivo>    # restaurar una versión anterior
./respaldo.sh --listar                # respaldos de lo que no está en git
./preparar.sh                         # reconstruir el entorno
```
