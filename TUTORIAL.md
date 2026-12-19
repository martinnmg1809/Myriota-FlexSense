# Tutorial: Myriota FlexSense de cero a transmitir

Guía completa para poner en marcha un **Myriota FlexSense**: compilar firmware propio,
cargarlo, verificar que transmite por satélite, y conectarle un datalogger.

No asume conocimiento previo de Myriota. Si venís del **Myriota UltraLite**, leé primero
[la sección de diferencias](#si-venis-del-ultralite).

**Tiempo estimado:** 30 min de setup + 1 hora de prueba de campo.

---

## Índice

1. [Qué es el FlexSense](#1-qué-es-el-flexsense)
2. [Qué necesitás antes de empezar](#2-qué-necesitás-antes-de-empezar)
3. [Preparar la computadora](#3-preparar-la-computadora)
4. [Los dos binarios del SDK](#4-los-dos-binarios-del-sdk)
5. [Compilar el firmware](#5-compilar-el-firmware)
6. [Cargar el firmware al módulo](#6-cargar-el-firmware-al-módulo)
7. [Ver qué está haciendo el módulo](#7-ver-qué-está-haciendo-el-módulo)
8. [La prueba de campo](#8-la-prueba-de-campo)
9. [Verificar que el mensaje llegó](#9-verificar-que-el-mensaje-llegó)
10. [Conectar un datalogger](#10-conectar-un-datalogger)
11. [Referencia rápida](#referencia-rápida-de-comandos)
12. [Problemas frecuentes](#problemas-frecuentes)

---

## 1. Qué es el FlexSense

Un dispositivo de IoT satelital **autónomo**. No es un módem que colgás de un
microcontrolador: trae su propio procesador (ARM Cortex-M4), y **tu código C corre
adentro de él**.

```
┌─────────────────────────────────────┐
│  FlexSense                          │
│                                     │
│   Cortex-M4 · 38 kB flash · 4 kB RAM│ ← acá corre tu código
│   GNSS · BLE · radio satelital      │
│   2x AA litio · IP67                │
│                                     │
└──────────────┬──────────────────────┘
               │ cable de 14 hilos (3 m)
               ↓
     sensores / datalogger
```

Manda mensajes **direct-to-orbit**: el módulo transmite directo a nanosatélites en
órbita baja, sin celular ni internet. Las reglas del juego:

| Regla | Valor | Por qué importa |
|---|---|---|
| Tamaño de mensaje | **20 bytes** | obliga a empaquetar en binario, no texto |
| Transmisión | solo cuando pasa un satélite | no hay tiempo real |
| Flash para tu código | 38 kB | no entra cualquier cosa |
| RAM | 4 kB | nada de buffers grandes |

> **Encolar no es transmitir.** `FLEX_MessageSchedule()` pone el mensaje en una cola.
> La transmisión ocurre cuando hay un satélite a la vista. Para Santiago son ~26 pasos
> por día, con un hueco promedio de 54 min (ver [`pasos.py`](pasos.py)).

### Si venís del UltraLite

El UltraLite era un módulo esclavo que manejabas con comandos AT por UART desde un
ESP32. El FlexSense **reemplaza al ESP32 también**.

| | UltraLite | FlexSense |
|---|---|---|
| Arquitectura | módulo + MCU externo | dispositivo autónomo |
| SDK | `Myriota/SDK` | `Myriota/Flex-SDK` |
| Header | `myriota_user_api.h` | `flex.h` |
| Build | `make` | `meson` + `ninja` |
| Serie de debug | 9600 | **115200** |

El modelo de programación es **el mismo**, solo cambia el prefijo:

| UltraLite | FlexSense |
|---|---|
| `AppInit()` | `FLEX_AppInit()` |
| `ScheduleJob(f, ASAP())` | `FLEX_JobSchedule(f, FLEX_ASAP())` |
| `ScheduleMessage(buf, n)` | `FLEX_MessageSchedule(buf, n)` |
| `MinutesFromNow(15)` | `FLEX_MinutesFromNow(15)` |
| `Sleep(seg)` | `FLEX_Sleep(seg)` |
| `LedTurnOn()` | `FLEX_LEDGreenStateSet(FLEX_LED_ON)` |
| `TimeGet()` | `FLEX_TimeGet()` |
| `MAX_MESSAGE_SIZE 20` | sin constante: `FLEX_MessageBytesFree()` |

**Un patrón a NO repetir.** En el UltraLite se podía escribir un job con
`while(1) { ... Sleep(900); }`. En FlexSense eso impide que el sistema entre en
bajo consumo. Un job tiene que **retornar** cuándo quiere volver a correr:

```c
static time_t MiJob(void) {
  /* ... trabajo ... */
  return FLEX_MinutesFromNow(15);   // el sistema duerme solo hasta entonces
}
```

---

## 2. Qué necesitás antes de empezar

### Hardware
- Un **Myriota FlexSense**
- **Cable USB-C de datos** (uno de solo carga no sirve: el puerto ni aparece)
- Opcional: 2 pilas **AA de litio** (tipo L91). También funciona alimentado por USB.

### Software
- **Ubuntu 24.04** es lo que soporta oficialmente el SDK. En Windows se usa un
  DevContainer de VSCode; en macOS funciona con un venv.
- Python ≥ 3.10, git, y `sudo` para instalar el toolchain una sola vez.

### Acceso
- Una cuenta de **Myriota Device Manager**. Hace falta para:
  descargar dos binarios del SDK, registrar el módulo, y ver los mensajes recibidos.

> Si la cuenta no es tuya (por ejemplo, es de tu institución), **no necesitás que te
> den la contraseña**. Ver [PEDIDOS_PROFESOR.md](PEDIDOS_PROFESOR.md): con que alguien
> corra un comando una vez y te pase dos archivos, alcanza para siempre.

---

## 3. Preparar la computadora

```bash
git clone <este-repo> myriota && cd myriota
./preparar.sh
```

El script es **idempotente**: corrélo las veces que quieras. Hace cinco cosas:

1. Clona `Flex-SDK` y `Flex-Reference-Applications` de Myriota
2. Instala el toolchain de ARM en `/opt/gcc-arm-13_2_1` (pide sudo)
3. Enlaza `firmware/main.c` dentro del SDK
4. Crea un venv con meson, ninja y pyserial
5. Verifica si están los binarios del SDK

Para solo diagnosticar sin instalar nada:

```bash
./preparar.sh --revisar
```

### ⚠️ El toolchain tiene que ser el de ARM, no el de la distribución

Esto cuesta horas si no lo sabés. Ubuntu tiene un paquete `gcc-arm-none-eabi` que
reporta la **misma versión** (13.2.1) que el toolchain oficial de ARM. Pero genera
código más grande, y **el firmware no entra en los 38 kB de flash** — se pasa por 1-2 kB
incluso con la plantilla vacía del SDK:

```
ld: region `FLASH' overflowed by 1208 bytes
```

`preparar.sh` instala el correcto y `compilar.sh` lo pone primero en el PATH. Si
compilás a mano, acordate:

```bash
export PATH="/opt/gcc-arm-13_2_1/bin:$PATH"
```

---

## 4. Los dos binarios del SDK

El Flex-SDK **no publica en GitHub** la librería compilada ni la imagen del sistema.
Hay que bajarlas autenticado:

```bash
cd Flex-SDK && source .venv/bin/activate && python scripts/download_binaries.py
```

Pide usuario y contraseña de Device Manager (la contraseña no se ve al tipear, es
normal). Baja dos archivos y valida su sha256:

```
Flex-SDK/subprojects/libflex/lib/libflex-v1.8.0.a                       (~900 kB)
Flex-SDK/subprojects/libflex/system_image/system_image-2.2.0-FlexSense.bin (~200 kB)
```

**Es por única vez.** Una vez que están en disco, compilás y flasheás indefinidamente
sin volver a necesitar la cuenta.

Sin ellos, el build se corta con:
```
Missing ".../system_image-2.2.0-FlexSense.bin"
```

> El script deja un token en `~/.cache/myriota/token`, válido ~30 días. Si la cuenta
> no es tuya, borralo cuando termines: `rm ~/.cache/myriota/token`. Los binarios ya
> descargados siguen funcionando.

---

## 5. Compilar el firmware

```bash
./compilar.sh
```

Salida:

```
  FLASH  [#########################.....]  33332 / 38912 B   85.7%   libre 5580 B
  RAM    [###########...................]   1612 / 4096 B   39.4%   libre 2484 B
```

Prestale atención a esos números: **38 kB de flash se llenan rápido**. Lo más caro suele
ser `printf` con floats y los strings de formato.

Genera dos binarios:

| Archivo | Cuándo usarlo |
|---|---|
| `user_application.with_network_info.bin` | **flasheo por línea de comandos** |
| `user_application.no_network_info.bin` | app móvil FlexAssist, opción "local file" |

### Variante para trabajar en interiores

Sin vista al cielo el módulo nunca consigue fix GNSS y no llega a transmitir. Para
probar que tu código corre, sin salir:

```bash
./compilar.sh --interior
```

Compila con `-Dskip_gnss=true`, que usa una posición por defecto.
**Nunca uses esta variante para la prueba real.**

---

## 6. Cargar el firmware al módulo

Conectá el FlexSense por USB-C.

### La primera vez (o al cambiar de versión del SDK)

```bash
./flashear.sh --sistema
```

Carga la **imagen del sistema** y después la **aplicación de usuario**, en ese orden.

> **Regla de oro:** si flasheás el system image, *tenés que* volver a flashear la
> aplicación de usuario — la imagen la sobrescribe. El script ya lo hace en orden.

### Las veces siguientes

```bash
./flashear.sh
```

Solo la aplicación. Es lo que vas a correr cada vez que cambies el código.

### Leer la identidad del módulo

```bash
./flashear.sh --info
```

Imprime Module ID, código de registro y versiones. Necesitás el **Module ID** para
consultar los mensajes y el **código de registro** para dar de alta el módulo.

> Cada operación pide reconectar el USB: el bootloader solo se puede capturar durante
> el arranque del módulo. Es normal, no es un error.

### Cómo saber qué versión necesita tu módulo

El banner de arranque dice qué tiene cargado:

```
System Image: 2.1.2 - Flexsense
Flex Library Version: 1.7.0
Flex SDK: 2.5.0
```

Si el SDK de este repo es más nuevo (2.6.1 / libflex 1.8.0 / system image 2.2.0),
**flashear el system image es obligatorio, no opcional**. El firmware de este repo usa
APIs que aparecieron en la 2.6.0 (`FLEX_MessageQueueStatus()`, `FLEX_MessageSlotsMax()`,
y el ID que devuelve `FLEX_MessageSchedule()`).

---

## 7. Ver qué está haciendo el módulo

```bash
source Flex-SDK/.venv/bin/activate && python3 capturar.py
```

Abre el puerto serie (115200 8N1), muestra todo en pantalla, lo guarda con timestamps
en `registros/` y **marca los eventos importantes**:

```
·· versiones e identidad
>> intento de fix GNSS
** posición o mensajes
!! error o fix fallido
```

**Por qué no usar `updater.py -l`:** ese es un volcado en vivo sin reconexión. Cuando el
módulo se resetea o entra en sleep, el puerto USB desaparece y el script muere. Afuera,
esperando un fix de 90-120 s, perdés la sesión entera. `capturar.py` reabre el puerto solo.

Para analizar un log viejo:

```bash
python3 capturar.py --resumen registros/campo-20261210-160920.log
```

---

## 8. La prueba de campo

El procedimiento completo está en **[SALIDA_CAMPO.md](SALIDA_CAMPO.md)** — escrito para
leer afuera. El resumen:

1. **Arrancá la captura primero**, antes de conectar nada (si no, te perdés el banner)
2. Conectá el USB
3. **Apretá el botón físico una vez** — el FlexSense viene en *soft off* a 1-2 µA y no
   arranca solo
4. Salí con la notebook, **cielo despejado**, lejos de paredes y ventanas
5. Esperá: el fix GNSS tarda **90 a 120 segundos**
6. Ctrl+C al terminar; imprime un resumen

### Cuándo salir

```bash
python3 pasos.py
```

Lee los Access Times exportados de Device Manager y te dice los próximos pasos
satelitales en hora local, clasificados por calidad:

```
Thu 10-Dec 20:41 local  (23:41 UTC)  8:01  elev  82.4°  EXCELENTE  en 4h 33m
```

La **elevación** es cuán cerca del cenit pasa el satélite. A 80° pasa casi por encima
tuyo; a 15° raspa el horizonte y el enlace es mucho peor.

> El **fix GNSS no necesita un paso satelital**: se consigue en cualquier momento con
> vista al cielo. Apuntar a un paso bueno te da las dos cosas en la misma salida.

---

## 9. Verificar que el mensaje llegó

```bash
cd Flex-SDK && source .venv/bin/activate && ./scripts/message_store.py query <MODULE_ID>
```

Devuelve JSON con los mensajes recibidos. Requiere credenciales de Device Manager.

Después, decodificá el payload:

```bash
python3 payload.py <hex>
```

### Si no aparece nada

Antes de culpar al módulo, verificá **que esté dado de alta en la cuenta**. Un módulo
sin registrar transmite igual, pero los mensajes no quedan en ningún lado. Se registra
en Device Manager con el código que da `./flashear.sh --info`.

### La solución a largo plazo: un *destination*

Device Manager permite configurar un **webhook** al que empuja cada mensaje recibido.
Con eso los datos llegan solos, sin que nadie entre a la cuenta.

---

## 10. Conectar un datalogger

Todo el detalle está en **[CONEXIONES.md](CONEXIONES.md)**: el pinout de los 14 hilos,
la integración con un Campbell CR350 por Modbus, y el diseño del payload.

Lo esencial del cable:

| Color | Señal |
|---|---|
| NARANJA | Analog in (0-10 V o 4-20 mA) |
| AMARILLO / VERDE | Digital I/O 1 y 2 |
| ROSA / AZUL-BLANCO | RS-232 Rx / Tx |
| **GRIS / BLANCO** | **RS-485 A / B** |
| NEGRO-BLANCO | Signal ground |
| MARRÓN / NEGRO | Power out (5/12/24 V, máx **25 mA**) |
| ROJO / AZUL | depende de la variante — **ver CONEXIONES.md antes de conectar** |

> ⚠️ Hay dos variantes del cable según el número de serie. En las unidades `00...`
> los hilos **rojo y azul no se conectan**; en las `01...` son la entrada de 12-24 V.
> Equivocarse mete tensión donde no corresponde.

### Empaquetar los datos

Con 20 bytes por mensaje, un `struct` de C no alcanza:

| Enfoque | Tamaño |
|---|---|
| `struct` con alineación natural | 24 bytes — no entra |
| `struct` con `__attribute__((packed))` | 20 bytes — justo |
| Empaquetado a nivel de bit | **11 bytes** |

Las herramientas:

| Archivo | Qué hace |
|---|---|
| `firmware/payload.h` | empaquetador de bits en C (sirve para ARM y para el host) |
| `payload.py` | decodificador espejo, en Python |
| `test_payload.py` | **verifica que los dos coincidan** |

Ese test es el que importa: el modo de falla silencioso de este diseño es que el
empaquetador en C y el decodificador en Python se desincronicen. Alguien cambia un
ancho de campo en un lado, nada falla al compilar, y los datos se decodifican mal
durante semanas. El test corre 2000 casos aleatorios y compara campo por campo.

---

## Referencia rápida de comandos

```bash
./preparar.sh              # instalar todo lo que falte
./preparar.sh --revisar    # diagnosticar sin instalar
./compilar.sh              # compilar el firmware
./compilar.sh --interior   # compilar con skip_gnss (pruebas en interiores)
./compilar.sh --limpio     # borrar los builds y empezar de cero
./flashear.sh              # cargar la aplicación de usuario
./flashear.sh --sistema    # cargar system image + aplicación
./flashear.sh --info       # leer Module ID y código de registro
./verificar.sh             # correr todos los tests del proyecto
```

```bash
source Flex-SDK/.venv/bin/activate   # necesario para los de abajo

python3 capturar.py                  # capturar la salida serie
python3 capturar.py --resumen L.log  # analizar un log guardado
python3 pasos.py                     # próximos pasos satelitales
python3 payload.py <hex>             # decodificar un payload
python3 test_payload.py              # verificar C contra Python
```

---

## Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `region FLASH overflowed` | toolchain de la distro, no el de ARM | `./preparar.sh`; usar `/opt/gcc-arm-13_2_1` |
| `Missing system_image-*.bin` | faltan los binarios del SDK | [sección 4](#4-los-dos-binarios-del-sdk) |
| No aparece `/dev/ttyACM*` | cable de solo carga, o módulo en soft off | cable de datos; apretar el botón |
| El módulo no hace nada | nunca se apretó el botón | apretarlo una vez |
| `GNSS Fix Failed` adentro | normal, no hay vista al cielo | salir afuera, o `./compilar.sh --interior` |
| `GNSS Fix Failed` afuera | poca vista al cielo | lugar más abierto; esperar 5 min |
| Mensajes en `PENDIENTE` | todavía no pasó un satélite | `python3 pasos.py` |
| Mensajes en `EXPIRADO` | expiraron sin poder transmitirse | bajar la frecuencia de envío |
| El mensaje no aparece en el servidor | módulo sin registrar | registrarlo en Device Manager |
| Consumo en sleep > 1 mA | un job no termina | nada de `while(1)`: que **retorne** |
| Consumo en sleep > 100 µA | BLE advertising activo | desconectar la app FlexAssist |
| Consumo en sleep > 10 µA | periférico sin de-init | llamar los `De-Init` antes de terminar el job |
| `updater.py -i -c` solo da el ID | los flags son excluyentes | usar `./flashear.sh --info` |
| Prints raros del sistema | firmware BLE o system image viejos | actualizar con DeviceAssist / FlexAssist |

Si nada de esto aplica: `./verificar.sh` te dice qué parte del proyecto está rota.

---

## Para seguir

- **[CONEXIONES.md](CONEXIONES.md)** — pinout, CR350, diseño del payload
- **[SALIDA_CAMPO.md](SALIDA_CAMPO.md)** — checklist de la prueba de campo
- **[RECUPERACION.md](RECUPERACION.md)** — cómo encontrar y recuperar cualquier cosa
- **[DISPOSITIVO.md](DISPOSITIVO.md)** — datos del módulo concreto (no versionado)
- **[CLAUDE.md](CLAUDE.md)** — instrucciones para agentes de IA
