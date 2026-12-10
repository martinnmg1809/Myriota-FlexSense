# Prueba de envío — Myriota FlexSense

## Corrección importante sobre lo que te dije antes

Mirando solo el repo de GitHub concluí que nunca habías programado un módulo Myriota en C.
**Eso estaba mal.** En `/home/martinmora/SDK/` está el SDK del UltraLite con tu trabajo real
de enero 2026, y ahí ya usaste exactamente el mismo modelo de programación que pide el FlexSense.

Tu `SDK/hello_space/main.c` (22-ene-2026) es *casi literalmente* esta misma prueba:
payload hex de 8 bytes, `ScheduleMessage(..., 8)`, `ScheduleJob(..., ASAP())`,
`return MinutesFromNow(15)` para probar rápido. No estás empezando de cero: estás
reusando lo que ya sabías, con otro prefijo de funciones.

### Lo que sí cambia

| | UltraLite (enero 2026) | FlexSense (ahora) |
|---|---|---|
| Arquitectura | módulo + ESP32 adelante | dispositivo autónomo, sin MCU externo |
| SDK | `/home/martinmora/SDK` (`Myriota/SDK`) | `Flex-SDK/` (`Myriota/Flex-SDK`) |
| Header | `myriota_user_api.h` | `flex.h` |
| Build | `make` (Makefile por proyecto) | `meson setup` + `meson compile` |
| Carga | `tools/updater.py` | `scripts/updater.py` (mismos flags) |
| Serie debug | 9600 | **115200** 8N1 |
| Network info | carpeta `network_info/` por proyecto | se mergea en el `.bin` al compilar |
| Extra | — | BLE + app FlexAssist, botón físico, LEDs, batería |

### Traducción de la API — lo que ya sabés, renombrado

| UltraLite (lo que usaste) | FlexSense |
|---|---|
| `AppInit()` | `FLEX_AppInit()` |
| `ScheduleJob(f, ASAP())` | `FLEX_JobSchedule(f, FLEX_ASAP())` |
| `ScheduleMessage(buf, n)` | `FLEX_MessageSchedule(buf, n)` |
| `MinutesFromNow(15)` | `FLEX_MinutesFromNow(15)` |
| `SecondsFromNow(n)` / `HoursFromNow(n)` | `FLEX_SecondsFromNow(n)` / `FLEX_HoursFromNow(n)` |
| (no había) | `FLEX_Never()` — para que un job no se reprograme |
| `Sleep(seg)` | `FLEX_Sleep(seg)` |
| `LedTurnOn()` / `LedTurnOff()` | `FLEX_LEDGreenStateSet(FLEX_LED_ON/OFF)`, idem `Blue` |
| `TimeGet()` | `FLEX_TimeGet()` |
| `UARTInit(UART_1, 9600, ...)` | `FLEX_RS232Init()` / `FLEX_RS485Init()` |
| (no había) | `FLEX_GetBatteryVoltage()`, `FLEX_MessageSave()`, `FLEX_MessageQueueStatus()` |
| `MAX_MESSAGE_SIZE 20` | sin constante: consultá `FLEX_MessageBytesFree()` |

**El límite sigue siendo 20 bytes por mensaje.** Lo tenías anotado en
`SDK/examples/practica/main.c` y está como `#define MAX_MESSAGE_SIZE 20` en
`myriota_user_api.h`. El payload de esta prueba usa 8.

### Un patrón tuyo que en FlexSense rompe el bajo consumo

`SDK/noche_test/main.c` usa `Run()` con `while(1) { ... Sleep(900); }`. En FlexSense eso es
un antipatrón explícito: un job que no retorna impide que el sistema entre en sleep.
El troubleshooting del Flex-SDK lo lista como *"consumo nunca baja de 1 mA → el job no termina"*.

La forma correcta — y la que ya usaste bien en `hello_space` — es que el job **retorne**
cuándo quiere volver a correr, y dejar que el sistema duerma:

```c
static time_t MiJob(void) {
  /* ... trabajo ... */
  return FLEX_MinutesFromNow(15);   // el sistema duerme solo hasta entonces
}
```

---

## Estado real del entorno (verificado en esta máquina)

| Componente | Estado |
|---|---|
| Ubuntu 24.04.4 LTS | OK — es exactamente lo que pide el Flex-SDK |
| `/opt/gcc-arm-13_2_1` | **ya instalado** (lo pusiste en enero para el UltraLite) |
| `/usr/bin/arm-none-eabi-gcc` 13.2.1 | OK — es el que toma el build, misma versión |
| meson 1.12.1 / ninja 1.13.2 | OK — instalados en `Flex-SDK/.venv` |
| pyserial / pyOpenSSL / requests | OK — mismo venv |
| Cuenta de Device Manager | **no es nuestra** — la administra el profesor, que prefiere no compartir credenciales. Ver [PEDIDOS_PROFESOR.md](PEDIDOS_PROFESOR.md) |
| Token cacheado | vencido y además de otra cuenta; irrelevante |
| `libflex.a` + `system_image.bin` | **FALTAN** — requieren login |
| Dispositivo conectado | **OK** — responde en `/dev/ttyACM0` a 115200 |
| Module ID | **`<MODULE_ID>`** (leído del device el 4-dic-2026) |
| Registration code | **`<CODIGO-DE-REGISTRO>`** |
| Variante del módulo | M2-24 |
| BLE FW en el device | v1.1.0 |
| System Image en el device | **2.1.2** — hay que subirlo a 2.2.0 |
| Flex Library en el device | **1.7.0** — el SDK clonado usa 1.8.0 |
| Flex SDK en el device | **2.5.0** — el repo clonado es 2.6.1 |
| Fix GNSS | falló en interiores (esperado) |
| Usuario en grupo `dialout` | OK — el puerto serie no necesita sudo |

### Dos rutas muertas en tu `~/.profile`

```
export PATH="$PATH:~/SDK/tools"     # el ~ entre comillas NO se expande
export PATH="$PATH:/opt/gcc-arm/bin" # ese directorio no existe; es /opt/gcc-arm-13_2_1
```

No rompen nada hoy (el build toma el gcc de `/usr/bin`, misma versión 13.2.1), pero si
alguna vez te preguntás por qué `updater.py` no está en el PATH, es por esto. El arreglo:

```bash
sed -i 's|export PATH="$PATH:~/SDK/tools"|export PATH="$PATH:$HOME/SDK/tools"|; s|export PATH="$PATH:/opt/gcc-arm/bin"|export PATH="$PATH:/opt/gcc-arm-13_2_1/bin"|' ~/.profile
```

---

## Requisitos que no puedo resolver yo

1. **Login a Device Manager** — el token venció, hay que volver a autenticarse
   (el script pide usuario y contraseña de forma interactiva).
2. **El FlexSense registrado** en Device Manager con su *registration code*.
3. **Cable USB-C de datos** (no de solo carga).
4. **Firmware BLE actualizado** — solo por DeviceAssist (PC) o app FlexAssist, **no** por CLI.
   Si el terminal imprime cosas raras del sistema, suele ser esto.

---

## ⚠️ El system image NO es opcional en este equipo

El device trae **Flex SDK 2.5.0 / libflex 1.7.0 / system image 2.1.2**. El firmware de
`src/main.c` usa tres cosas que aparecieron en **v2.6.0**:

- `FLEX_MessageQueueStatus()`
- `FLEX_MessageSlotsMax()`
- que `FLEX_MessageSchedule()` **devuelva un message ID** (antes no lo hacía)

Así que hay dos caminos:

**A — actualizar el device (recomendado).** Flashear `system_image-2.2.0-FlexSense.bin`
y después la app de usuario compilada con el repo en `main` (2.6.1). Es lo que describe
el Paso 3.

**B — quedarse en 2.5.x.** `git checkout v2.5.1` en `Flex-SDK/`, correr
`download_binaries.py` de ese tag (baja libflex 1.7.x y system image 2.1.x) y **sacar del
firmware** las tres APIs de arriba: la función `ImprimirCola()` completa, y tratar el retorno
de `FLEX_MessageSchedule()` como 0/negativo en vez de como un ID.

Las dos necesitan el login igual, así que no hay razón para elegir B salvo que no quieras
tocar el system image.

> Recordá: **si flasheás el system image, tenés que volver a flashear la app de usuario.**

## Paso 1 — Conseguir los binarios del SDK

**No tenemos la cuenta de Device Manager**: la administra el profesor. El script

```bash
source .venv/bin/activate && python scripts/download_binaries.py
```

pide usuario y contraseña, así que no podemos correrlo nosotros. Lo que hay que pedir
está en [PEDIDOS_PROFESOR.md](PEDIDOS_PROFESOR.md): que lo corra él una vez y nos pase
los dos archivos. Después van en:

```
Flex-SDK/subprojects/libflex/lib/libflex-v1.8.0.a
Flex-SDK/subprojects/libflex/system_image/system_image-2.2.0-FlexSense.bin
```

Con esos dos archivos el build funciona para siempre sin volver a necesitar la cuenta.

## Paso 2 — Compilar

```bash
cd /home/martinmora/myriota/Flex-SDK && source .venv/bin/activate && meson setup --cross-file ./flex-crossfile.ini -Dexamples=false build && meson compile -C build
```

Genera en `build/`:
- `user_application.with_network_info.bin` → **la que se flashea por CLI**
- `user_application.no_network_info.bin` → solo para la app FlexAssist con "local file"

Fijate que acá el network info **ya viene mergeado en el binario**. En el UltraLite vos
corrías el merge aparte (`tools/merge_binary.py -n raw_binary/networkinfo.bin ...`, se ve
en `SDK/testlog`). Ahora lo hace meson.

### Para iterar en interiores

Sin vista al cielo no hay fix GNSS y nunca llega a transmitir. Para probar que el código corre:

```bash
meson setup -Dskip_gnss=true --cross-file ./flex-crossfile.ini -Dexamples=false build-indoor && meson compile -C build-indoor
```

**Para la prueba real de transmisión, compilá sin `skip_gnss`.**

## Paso 3 — Flashear

Conectá el FlexSense por USB-C y confirmá el puerto:

```bash
ls /dev/ttyUSB* /dev/ttyACM*
```

Leé el ID del módulo y el código de registro (anotá el ID, lo necesitás para verificar):

```bash
cd /home/martinmora/myriota/Flex-SDK && source .venv/bin/activate && ./scripts/updater.py -i -c
```

**System image** — una sola vez por versión de SDK:

```bash
./scripts/updater.py -f ./subprojects/libflex/system_image/system_image-*.bin
```

**Aplicación de usuario** — cada vez que cambiás el código:

```bash
./scripts/updater.py -m ./build/user_application.with_network_info.bin -s
```

> ⚠️ Si flasheás el system image, **tenés que volver a flashear la aplicación de usuario**.

Flags útiles (los mismos que ya usabas): `-s` arranca la app al terminar, `-p /dev/ttyACM0`
puerto explícito, `-l` escucha el serie, `-w` espera a que aparezca el puerto.

## Paso 4 — Ver la salida por serie

El updater puede quedarse escuchando (no hace falta otra terminal):

```bash
./scripts/updater.py -l
```

O cualquier terminal serie a **115200, 8N1, sin paridad, sin control de flujo**:

```bash
screen /dev/ttyACM0 115200
```

Ojo: **115200**, no los 9600 del UltraLite.

## Paso 5 — La prueba física

1. Poné las baterías (par de AA de litio L91) o dejá el USB conectado.
2. **Apretá el botón físico una vez.** De fábrica está en *soft off* consumiendo 1-2 µA;
   no arranca hasta el primer botonazo. Esto no existía en el UltraLite.
3. Dejalo **afuera, con vista despejada al cielo**.
4. El fix GNSS tarda **90 a 120 segundos**. Sin sincronizar no hay timestamp válido ni transmisión.
5. El LED verde parpadea 1 segundo cada vez que se encola un mensaje.

### Encolar ≠ transmitir

`FLEX_MessageSchedule()` deja el mensaje en `PENDIENTE`. La transmisión real ocurre
**cuando pasa un satélite**. Para Santiago son ~26 pasos por día (`python3 pasos.py`;
hueco promedio 54 min, peor caso 4,2 h). Los horarios están en
Device Manager → **Access Times**.

Es la misma latencia LEO que ya documentaste en el README del UltraLite. Por eso el firmware
llama a `FLEX_MessageSave()`: la cola sobrevive si desconectás el USB o se resetea antes del paso.

## Paso 6 — Verificar que llegó

Con el module ID del paso 3:

```bash
cd /home/martinmora/myriota/Flex-SDK && source .venv/bin/activate && ./scripts/message_store.py query <MODULE_ID>
```

Es el mismo `message_store.py` que ya tenías en `SDK/tools/`. Opciones: `-f <epoch>` desde
cuándo, `-l <n>` cuántos.

También se ven en Device Manager, y ahí configurás un *destination* (webhook, AWS, TagoIO)
si querés rearmar el puente a InfluxDB como en `Practica-Myriota/backend/puente_real.py`.

## Paso 7 — Decodificar el payload

8 bytes binarios little-endian, no texto hex-en-ASCII como hacías antes:

| Bytes | Campo | Tipo |
|---|---|---|
| 0-1 | secuencia | `uint16` |
| 2-5 | tiempo Unix (reloj GNSS) | `uint32` |
| 6-7 | batería en mV (0 = alimentación externa) | `uint16` |

```bash
python3 /home/martinmora/myriota/decodificar.py 0500802032691c0c
```

```
sec=5     2025-12-05T00:00:00+00:00  bat=3100mV (bateria)
```

> **Diferencia con tu enfoque anterior:** en `hello_space` hacías
> `sprintf(message, "%04X%04X", t_int, h_int)` y enviabas 8 bytes de *texto* que
> representaban 4 bytes de datos — la mitad del aire desperdiciada. Acá el struct va
> empaquetado en binario: los 8 bytes son 8 bytes de datos reales. Con 20 bytes de límite
> y costo por mensaje, importa.

El decodificador también descarta el padding `cc...` que a veces agrega la red — el mismo
problema que ya habías resuelto en `puente_real.py`.

---

## Troubleshooting

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `Missing system_image-*.bin` al compilar | no corriste el paso 1 | `python scripts/download_binaries.py` |
| El script pide usuario/contraseña otra vez | token vencido (>30 días) | normal, volvé a loguearte |
| No aparece `/dev/ttyACM*` | cable de solo carga, o device en soft off | cable de datos; apretá el botón |
| Nunca consigue fix GNSS | poca vista al cielo | afuera; o `-Dskip_gnss=true` solo para probar código |
| Mensajes en `PENDIENTE` para siempre | todavía no pasó un satélite | mirá Access Times en Device Manager |
| Mensajes en `EXPIRADO` | expiraron sin poder transmitirse | bajá la frecuencia de envío |
| Consumo en sleep > 10 µA | periférico sin de-init | llamá los `De-Init` antes de terminar el job |
| Consumo en sleep > 100 µA | BLE advertising activo | desconectá la app FlexAssist |
| Consumo nunca baja de 1 mA | el job no termina | nada de `while(1)` en el job — que **retorne** el próximo tiempo |
| Prints raros del sistema | firmware BLE o system image viejos | actualizá con DeviceAssist / FlexAssist |

---

## Mapa de archivos

### Workspace nuevo (`/home/martinmora/myriota/`)

| Ruta | Qué es |
|---|---|
| `Flex-SDK/src/main.c` | el firmware de prueba (escrito para esto) |
| `Flex-SDK/src/main.c.orig-sdk` | plantilla original del SDK, por si querés volver |
| `Flex-SDK/.venv/` | meson, ninja y requirements |
| `DISPOSITIVO.md` | **ID, registration code y versiones del módulo** (no subir a repo público) |
| `decodificar.py` | decodificador del payload de 8 bytes |
| `Flex-Reference-Applications/` | apps de referencia oficiales (tracker, 4-20mA, pulse counter) |
| `repo-referencia/` | clon de tu repo de GitHub |

### Tu trabajo anterior

| Ruta | Qué es |
|---|---|
| `/home/martinmora/SDK/hello_space/main.c` | **tu prueba de envío del UltraLite** — el análogo directo de esto |
| `/home/martinmora/SDK/noche_test/main.c` | prueba nocturna, con el patrón `while(1)` que conviene no repetir |
| `/home/martinmora/SDK/examples/practica/main.c` | el puente UART ESP32 → Myriota, con el envío satelital comentado |
| `/home/martinmora/SDK/testlog` | log de un build exitoso (FLASH 43%, RAM 20%) |
| `/home/martinmora/Practica-Myriota/` | idéntico al repo de GitHub, árbol limpio, + un `.env` real con el token de TagoIO |

### Lo que se perdió

`firmware/main.cpp`, `hardware/conexiones.md` y `docs/informe_Tecnico.md` están en **0 bytes**
tanto en GitHub como en `Practica-Myriota/` — se commitearon vacíos en `da41df2` y nunca se
volvieron a tocar. **El sketch del ESP32 con los comandos AT no existe en ninguna parte de
esta máquina.** Lo que sobrevive es la descripción del protocolo en el README (pinout,
handshake `AT`→`OK`, `AT+TIME=?`, terminador `\r` estricto) y el lado Myriota en
`SDK/examples/practica/main.c`.

Para el FlexSense no importa: no hay ESP32 ni AT en esta arquitectura.
