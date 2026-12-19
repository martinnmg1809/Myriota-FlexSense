# Myriota FlexSense — telemetría satelital de lluvia

Firmware y herramientas para un **Myriota FlexSense**: un dispositivo de IoT satelital
que transmite *direct-to-orbit*, sin celular ni internet.

**Objetivo:** leer un datalogger **Campbell Scientific CR350** por Modbus RTU sobre
RS-485, empaquetar mediciones de lluvia en los 20 bytes que permite un mensaje Myriota,
y transmitirlas por satélite.

Sucesor de [`Modulo-Myriota`](https://github.com/martinnmg1809/Modulo-Myriota), que
usaba un **Myriota UltraLite** detrás de un ESP32 con comandos AT. El FlexSense es
autónomo: el código corre adentro y reemplaza también al ESP32.

---

## Arranque rápido

```bash
git clone <este-repo> myriota && cd myriota
./preparar.sh      # clona SDKs, instala toolchain, crea el venv
./verificar.sh     # compila y corre todos los tests
```

Falta un paso que necesita credenciales de Device Manager: descargar dos binarios del
SDK. Está explicado en [TUTORIAL.md §4](TUTORIAL.md#4-los-dos-binarios-del-sdk).

Después:

```bash
./compilar.sh      # compila el firmware
./flashear.sh      # lo carga al módulo por USB-C
```

**¿Usás un agente de IA?** Leé [CLAUDE.md](CLAUDE.md): tiene el setup autónomo y las
trampas conocidas.

---

## Documentación

| Documento | Para qué |
|---|---|
| **[TUTORIAL.md](TUTORIAL.md)** | **empezá acá** — de cero a transmitir, paso a paso |
| [CONEXIONES.md](CONEXIONES.md) | pinout del cable de 14 hilos, CR350 por Modbus, diseño del payload |
| [SALIDA_CAMPO.md](SALIDA_CAMPO.md) | checklist de la prueba de campo |
| [RECUPERACION.md](RECUPERACION.md) | cómo encontrar y recuperar cualquier cosa |
| [PEDIDOS_PROFESOR.md](PEDIDOS_PROFESOR.md) | qué pedirle al dueño de la cuenta de Device Manager |
| [CLAUDE.md](CLAUDE.md) | instrucciones para agentes de IA |

---

## Comandos

```bash
./preparar.sh [--revisar]   instalar todo / solo diagnosticar
./compilar.sh [--interior]  compilar firmware / variante sin GNSS
./flashear.sh [--sistema]   cargar al módulo / incluir system image
./flashear.sh --info        leer Module ID y código de registro
./verificar.sh              correr todos los tests
./respaldo.sh               respaldar lo que no está en git
```

Con el venv activo (`source Flex-SDK/.venv/bin/activate`):

```bash
python3 capturar.py         capturar la salida serie, con reconexión
python3 pasos.py            próximos pasos satelitales
python3 payload.py <hex>    decodificar un payload
python3 test_payload.py     verificar que C y Python coincidan
```

---

## Cómo está armado

```
firmware/main.c        el firmware — archivo real, versionado acá
   ↑ symlink
Flex-SDK/src/main.c    el SDK compila a través del enlace
```

El firmware vive **fuera** del clon del SDK a propósito. En el proyecto anterior el
código vivía dentro de un árbol ajeno y se perdió: `firmware/main.cpp` quedó
commiteado en 0 bytes y nunca se recuperó. Acá el archivo real es nuestro y sobrevive
a un `rm -rf Flex-SDK`. Un solo archivo real: no hay copias que puedan divergir.

### El payload

Un mensaje Myriota son **20 bytes**. Con los mismos campos:

| Enfoque | Tamaño |
|---|---|
| `struct` con alineación natural | 24 bytes — no entra |
| `struct` con `__attribute__((packed))` | 20 bytes — justo, sin margen |
| **Empaquetado a nivel de bit** | **11 bytes** |

`firmware/payload.h` empaqueta en C, `payload.py` decodifica en Python, y
`test_payload.py` **verifica que los dos coincidan** con 2000 casos aleatorios. Ese test
existe porque el modo de falla de este diseño es silencioso: si los dos lados se
desincronizan, nada falla al compilar y los datos bajan mal durante semanas.

---

## Estado

| Área | Estado |
|---|---|
| Entorno de build | funcionando |
| Firmware de prueba | compila (85,7% de flash) — **todavía no se flasheó** |
| Empaquetado de payload | funcionando, tests pasan |
| Pinout del cable | documentado desde el manual oficial |
| Integración CR350 | diseñada — **el CRBasic no se probó** |
| Prueba de campo | pendiente: el fix GNSS falló en interiores |
| Verificación de recepción | pendiente: requiere Device Manager |

**Decisión abierta:** falta identificar el modelo del sensor de lluvia. Un pluviómetro
de balancín da cantidad pero **no** tipo de precipitación — eso requiere un disdrómetro.
El esquema de payload es un placeholder hasta saberlo.

---

## Hardware y referencias

| | |
|---|---|
| Módulo | Myriota FlexSense (FS-S-2A) |
| Datalogger | Campbell Scientific CR350 |
| Enlace | Modbus RTU sobre RS-485 |
| [Flex-SDK](https://github.com/Myriota/Flex-SDK) | SDK oficial |
| [Manual del FlexSense](https://downloads.myriota.com/Developer+Site/FlexSense/Myriota+FlexSense+User+Guide+v4-0.pdf) | público, sin login |
| [Manual del CR350](https://s.campbellsci.com/documents/au/manuals/cr350.pdf) | público |
| [Device Manager](https://devicemanager.myriota.com/) | requiere cuenta |
