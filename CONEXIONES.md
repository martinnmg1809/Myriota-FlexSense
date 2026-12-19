# Conexiones del FlexSense — cable de 14 hilos

Fuente: **Myriota FlexSense User Guide v04** (ORI9001-04, Jul 2025), tablas 5A/5B y
diagramas 14-17. El PDF está en [`docs/FlexSense-UG-v4-0.pdf`](docs/FlexSense-UG-v4-0.pdf).

Descarga original (no requiere login):
```
https://downloads.myriota.com/Developer+Site/FlexSense/Myriota+FlexSense+User+Guide+v4-0.pdf
```

El cable preinstalado mide **3 m** y lleva **14 hilos** en un extremo libre. Se puede
cortar a la medida necesaria. **Hay que recortar todos los hilos que no uses** para evitar
cortocircuitos accidentales, y sellar la terminación para no comprometer el IP67.

---

## ⚠️ Antes de tocar nada: hay dos variantes del cable

El significado de los hilos **rojo** y **azul** cambia según el número de serie:

| Nº de serie empieza con | Variante | ROJO | AZUL |
|---|---|---|---|
| `00...` | **sin** entrada de alimentación | **NO CONECTAR** | **NO CONECTAR** |
| `01...` | con entrada de alimentación | PWR IN + (12-24 VDC) | PWR IN − |

**Fijate con qué empieza el número de serie de tu unidad.** Si empieza con `00`,
aplica la **tabla 5A: sin entrada de alimentación**, donde rojo y azul **no se conectan**.
El Module ID se lee con `./flashear.sh --info` y queda anotado en `DISPOSITIVO.md`
(que no se versiona).

> Verificalo en la etiqueta física antes de cablear. Las tablas del manual se refieren
> al **número de serie**, que no necesariamente coincide con el Module ID que reporta
> `updater.py`. Si el serial empieza con `01`, aplicá la tabla 5B.
>
> Alimentar 12-24 V por el rojo en una unidad `00...` es meter tensión donde no corresponde.

---

## Pinout completo (variante `00...`, la tuya)

| Color del hilo | Señal | Interfaz | Notas |
|---|---|---|---|
| **NARANJA** | ANALOG IN | Analógica | 0-5 V, 0-10 V o 4-20 mA. Configurable por software entre modo tensión y modo corriente |
| **AMARILLO** | DIGITAL I/O 1 | Digital | Open-drain. Soporta wakeup |
| **VERDE** | DIGITAL I/O 2 | Digital | Open-drain. Soporta wakeup **y** contador de pulsos |
| **ROSA** | RS232 RX | Serie | Referenciado a SIGNAL GND |
| **AZUL/BLANCO** | RS232 TX | Serie | Referenciado a SIGNAL GND |
| **GRIS** | RS-485 A | Serie | |
| **BLANCO** | RS-485 B | Serie | |
| **ROJO/BLANCO** | I2C SDA | I2C | Cable de **1 m máximo** |
| **VIOLETA** | I2C SCL | I2C | Cable de **1 m máximo** |
| **NEGRO/BLANCO** | SIGNAL GND | Común | Masa de señal para analógica, digital y comunicaciones |
| **MARRÓN** | PWR OUT + | Alimentación | Salida 5 V ±10%, 12 V ±5% o 24 V ±5%. **Máx. 25 mA** |
| **NEGRO** | PWR OUT − | Alimentación | |
| **ROJO** | — | — | **No conectar** en esta variante |
| **AZUL** | — | — | **No conectar** en esta variante |

**RS-232 y RS-485 comparten el mismo puerto serie.** Se elige uno u otro por software,
no se pueden usar los dos a la vez.

---

## Especificaciones eléctricas

### Digital I/O (nota 1 del manual)

- **Salida**: open-drain, con pull-up interno a **3,3 V vía 10 kΩ**. Si necesitás otro
  nivel lógico, podés poner un pull-up externo de **hasta 24 V**.
- **Entrada**: tolera **hasta 24 V**, con umbral lógico de 3,3 V. Internamente va con
  pull-up a 3,3 V vía 10 kΩ.
- **El dispositivo externo tiene que llevar la entrada a nivel bajo** (ej. colector abierto).
  No alcanza con dejarla flotando.

### Serie (nota 2 del manual)

- El FlexSense está pensado **principalmente como maestro**.
- Puede funcionar como esclavo, pero **el sistema externo tiene que despertarlo** por una
  entrada digital antes de comunicar.
- Tras bajar el Digital I/O hay **~100 ms de retardo** mientras despierta el transceptor
  RS-485, antes de poder comunicar.
- Parámetros configurables: baudrate, paridad (none/even/odd), databits (8/9),
  stopbits (0.5/1/1.5/2).

### Límites que importan

| Límite | Valor |
|---|---|
| Buffer de recepción serie | **50 bytes** |
| Tamaño máximo de mensaje satelital | **20 bytes** |
| Corriente máxima de PWR OUT | **25 mA** |
| Longitud máxima del bus I2C | **1 m** |
| Flash / RAM del MCU | 38 kB / 4 kB |
| Temperatura de operación | −30 °C a +70 °C |

---

## Los dos escenarios para conectar un logger

Cuál aplica depende de **quién manda la conversación**.

### Escenario A — el logger es esclavo y el FlexSense lo consulta

El caso típico si el logger expone **Modbus RTU** sobre RS-485. El FlexSense despierta
según su propio schedule, pregunta, y se vuelve a dormir. Es el modo recomendado por Myriota.

| Hilo FlexSense | Va a |
|---|---|
| **GRIS** (RS-485 A) | A del logger |
| **BLANCO** (RS-485 B) | B del logger |

Dos hilos. Si el logger tiene su propia alimentación no hace falta nada más; si consume
≤25 mA podés alimentarlo con **MARRÓN** (+) y **NEGRO** (−).

![RS-485 como maestro](docs/diagramas/rs485-maestro.png)

Del lado del código: `lib/modbus` del SDK, con `MYRIOTA_ModbusReadHoldingRegisters()` /
`MYRIOTA_ModbusReadInputRegisters()`. Ejemplo completo en `Flex-SDK/examples/modbus/`.

### Escenario B — el logger manda y el FlexSense actúa de modem

El caso si el logger decide cuándo hay dato nuevo y lo empuja. **Este es el análogo
directo de tu proyecto con el ESP32**, pero con los roles invertidos: antes el ESP32
le hablaba al módulo Myriota por UART con comandos AT; ahora el logger le habla al
FlexSense por RS-485.

| Hilo FlexSense | Va a |
|---|---|
| **VERDE** (Digital I/O 2) | Salida digital del logger (activo bajo) — señal de wakeup |
| **GRIS** (RS-485 A) | A del logger |
| **BLANCO** (RS-485 B) | B del logger |
| **NEGRO/BLANCO** (Signal GND) | GND del logger |

![RS-485 como modem](docs/diagramas/rs485-modem.png)

**El protocolo** (ejemplo `Flex-SDK/examples/rs485_rs232/`):

1. El logger baja el Digital I/O a masa → despierta el FlexSense
2. Espera **~100 ms** a que arranque el transceptor RS-485
3. El FlexSense manda `READY\n`
4. El logger manda su dato terminado en `\n`
5. El logger vuelve a subir el Digital I/O
6. El FlexSense responde `\nOK\n` y encola el mensaje

Es el mismo handshake `AT` → `OK` que ya habías implementado, con otro vocabulario.

> **Ojo con el pin de wakeup.** El ejemplo del SDK usa `FLEX_EXT_DIGITAL_IO_1`
> (hilo **amarillo**) por defecto, pero el diagrama del manual cablea el
> **verde** (Digital I/O 2). Los dos soportan wakeup — lo importante es que el
> `WakeupPin` del código coincida con el hilo que realmente cableaste.
>
> Además: **solo un Digital I/O puede estar configurado como wakeup a la vez.**
> Configurar un segundo pisa al primero.

### Si el logger habla RS-232 en vez de RS-485

Mismo esquema, cambiando los hilos de datos:

| Hilo FlexSense | Va a |
|---|---|
| **ROSA** (RS232 RX) | TX del logger |
| **AZUL/BLANCO** (RS232 TX) | RX del logger |
| **NEGRO/BLANCO** (Signal GND) | GND del logger |

RX va contra TX y viceversa. Ambas señales se referencian a SIGNAL GND.

---

## Otros diagramas del manual

Sensor analógico 4-20 mA — **MARRÓN** (Power OUT) y **NARANJA** (Analog IN):

![Analógico 4-20mA](docs/diagramas/analog-4-20ma.png)

Contador de pulsos — **VERDE** (Digital I/O 2) y **NEGRO/BLANCO** (Signal GND),
contra un contacto normalmente abierto:

![Contador de pulsos](docs/diagramas/pulse-counter.png)

---

## El lado del código

| Qué | API |
|---|---|
| Abrir el puerto serie | `FLEX_SerialInit(FLEX_SERIAL_PROTOCOL_RS485, 115200)` |
| Config avanzada (paridad, stopbits) | `FLEX_SerialInitEx(FLEX_SerialExOptions)` |
| Leer / escribir | `FLEX_SerialRead(buf, n)` / `FLEX_SerialWrite(buf, n)` |
| Cerrar el puerto | `FLEX_SerialDeinit()` |
| Leer un pin digital | `FLEX_ExtDigitalIOGet(FLEX_EXT_DIGITAL_IO_2)` |
| Escribir un pin digital | `FLEX_ExtDigitalIOSet(pin, FLEX_EXT_DIGITAL_IO_LOW)` |
| Habilitar wakeup | `FLEX_ExtDigitalIOWakeupModify(pin, FLEX_EXT_DIGITAL_IO_WAKEUP_ENABLE)` |
| Registrar el handler de wakeup | `FLEX_ExtDigitalIOWakeupHandlerModify(fn, FLEX_HANDLER_MODIFY_ADD)` |
| Alimentar el sensor | `FLEX_PowerOutInit(FLEX_POWER_OUT_12V)` / `FLEX_PowerOutDeinit()` |

**Regla de consumo:** inicializar y des-inicializar el serie y el Power Out **dentro de
cada job**, nunca dejarlos abiertos. Si quedan activos, el FlexSense no baja a los µA de
sleep y te comés la batería. El manual lo repite para cada periférico.

El wakeup dispara **por flanco descendente**, y el handler corre como un job normal: tiene
que **retornar** para que el sistema vuelva a dormir.

---

## Ejemplos del SDK que sirven de base

| Ruta | Para qué |
|---|---|
| `Flex-SDK/examples/rs485_rs232/` | el modem del escenario B, completo |
| `Flex-SDK/examples/modbus/` | el maestro Modbus del escenario A |
| `Flex-SDK/examples/digital/` | leer y escribir un Digital I/O |
| `Flex-SDK/examples/event/` | manejar un evento de wakeup |
| `Flex-SDK/examples/analog/` | alimentar un sensor y leer corriente/tensión |
| `Flex-SDK/examples/i2c_bme280/` | I2C contra un sensor real |
| `Flex-Reference-Applications/002_sensor_4-20ma/` | aplicación 4-20 mA de punta a punta |
| `Flex-Reference-Applications/003_pulse_counter/` | contador de pulsos de punta a punta |

---

## Empaquetado: no hace falta un ESP32

El FlexSense tiene su propio Cortex-M4 (38 kB flash, 4 kB RAM) y corre tu código C.
El empaquetado se hace ahí, en el mismo job que lee el logger. El ESP32 del proyecto
anterior existía porque el UltraLite era un modem; acá no hay nada que delegar.

El problema no es dónde empaquetar sino **entrar en 20 bytes**:

| Enfoque | Tamaño |
|---|---|
| `struct` con alineación natural | **24 bytes** — ni siquiera entra |
| `struct` con `__attribute__((packed))` | **20 bytes** — justo, sin margen |
| Empaquetado a nivel de bit | **11 bytes** — 9 libres |

Mismos siete campos. La diferencia es no gastar 32 bits en un float cuando una
temperatura con 0,1 °C de resolución entra en 11.

### Las herramientas

| Archivo | Qué es |
|---|---|
| `firmware/payload.h` | empaquetador de bits, header-only, portable (compila para ARM y para el host) |
| `payload.py` | decodificador espejo + definición del esquema |
| `firmware/payload_selftest.c` | arnés de prueba, no va en el firmware |
| `test_payload.py` | compila el arnés y verifica que C y Python coincidan |

El riesgo real en esto es que el empaquetador en C y el decodificador en Python
se desincronicen: alguien cambia un ancho de campo en un lado, y los datos que
llegan del satélite se decodifican mal sin que nada falle de forma visible.
`test_payload.py` corre 2000 casos aleatorios contra las dos implementaciones
y falla si difieren en cualquier campo.

```bash
python3 test_payload.py
```

### Las tres técnicas

- **Entero crudo** para contadores y flags: `payload_put(&w, secuencia, 8)`.
- **Entero con época** para timestamps: 30 bits de segundos desde 2020 cubren
  34 años. Un `uint32` gasta 32 bits para llegar a 2106, que no sirve de nada.
- **Escalado** para magnitudes físicas: `payload_put_scaled(&w, temp, -40, 85, 11)`
  cuantiza el rango en 2048 niveles de 0,061 °C. Satura en los extremos en vez
  de dar basura si el sensor se va de rango.

El precio del escalado es visible: pedir 3050 mV de batería y recibir 3048 es el
paso de cuantización de 8 bits sobre 1600 mV. Se elige cuántos bits según la
resolución que el dato realmente merece.

## Integración con el logger: Campbell Scientific CR350

Fuentes: **CR350 Series Product Manual** (rev. 08/2024) y **CR350-Series Specifications**
(rev. 05/2026), de campbellsci.com. URLs al final de la sección.

### La decisión: FlexSense como cliente Modbus, CR350 como servidor

Los dos equipos tienen RS-485 y los dos hablan Modbus RTU, así que el enlace es directo.
La pregunta es quién manda, y conviene que sea el FlexSense:

- Myriota lo dice explícitamente: el FlexSense está pensado **principalmente como maestro**.
- Así el FlexSense **controla cuándo gasta batería**. Si el CR350 empujara datos, el
  FlexSense tendría que estar disponible cuando al logger se le ocurra.
- Son **3 hilos** en vez de 4: no hace falta la línea de wakeup.
- El CR350 en reposo consume 0,5 mA y está siempre escuchando mientras tenga alimentación.
  No le cuesta nada esperar.

En terminología Campbell moderna es *cliente/servidor* en lugar de maestro/esclavo:
el FlexSense es el **cliente**, el CR350 el **servidor**.

### Cableado

| FlexSense | CR350 | Nota |
|---|---|---|
| **GRIS** (RS-485 A) | COM2, terminal **Tx (A−)** | |
| **BLANCO** (RS-485 B) | COM2, terminal **Rx (B+)** | |
| **NEGRO/BLANCO** (Signal GND) | **RG** | masa resistiva, 100 Ω, pensada justo para esto |

**RS-485 existe solo en COM2 y COM3.** Los terminales C1/C2 no lo soportan: hacen SDI-12,
TTL y RS-232 0-5 V, pero no RS-485. Si cableás contra C1/C2 no va a funcionar nunca.

El terminal **RG** del CR350 es masa con 100 Ω en serie, puesta ahí específicamente para
desacoplar señales RS-485. Es mejor destino que un `G` común.

> **La trampa clásica de RS-485: la polaridad A/B no está estandarizada entre fabricantes.**
> Campbell rotula `A−` y `B+`; Myriota rotula simplemente `A` y `B`. Si cableás gris→A−,
> blanco→B+ y no hay comunicación, **probá invirtiendo los dos hilos** antes de buscar el
> problema en el software. Es una señal diferencial: invertirlos no rompe nada.

### Alimentación: independientes

No alimentes el CR350 desde el PWR OUT del FlexSense. El FlexSense entrega **25 mA** y el
CR350 necesita 12 VDC en BAT o 16-32 VDC en CHG, con consumos muy por encima de eso. Cada
uno con su fuente; lo único que comparten es la referencia de masa vía RG.

### Las tres trampas del lado Modbus

1. **El CR350 es little-endian.** El manual lo dice explícitamente. Para valores de 32 bits
   repartidos en dos registros, el orden de palabras importa. Con registros de 16 bits
   sueltos no hay problema.
2. **Holding vs input registers.** Holding se leen con función **03** y se listan con offset
   40000; input con función **04** y offset 30000. El esqueleto usa holding, o sea
   `MYRIOTA_ModbusReadHoldingRegisters()` del lado FlexSense.
3. **Un comando por vez.** El servidor Modbus procesa de a uno: el cliente tiene que esperar
   la respuesta o el timeout antes de mandar el siguiente.

### Los dos lados del código

| Archivo | Qué es |
|---|---|
| `cr350/servidor_modbus.cr1x` | CRBasic: publica un array como holding registers |
| `Flex-SDK/examples/modbus/` | el cliente del lado FlexSense, a adaptar |

El esqueleto de CRBasic **está sin probar**: no tengo un CR350 a mano y CRBasic solo
compila dentro de su propio editor. Revisalo antes de cargarlo.

La clave está en `ModbusServer(puerto, baud, direccion, ModbusDatos(), 0, formato)`:
el array `ModbusDatos()` **es** el mapa de registros. Su orden tiene que coincidir con el
esquema de empaquetado en `payload.py` y `firmware/payload.h`.

### Especificaciones relevantes del CR350

| Dato | Valor |
|---|---|
| Procesador | ARM Cortex-M4 @ 120 MHz |
| Almacenamiento de datos | 50 MB flash |
| Puertos RS-485 | 2 half duplex (COM2, COM3) |
| Velocidad RS-232 | 1200 a 115200 bps |
| Protocolos | Modbus RTU / ASCII / TCP, SDI-12, DNP3, PakBus |
| Consumo en reposo | 0,5 mA |
| Consumo con serie activo | +5 mA |
| Alimentación | BAT 12 VDC, o CHG 16-32 VDC |
| Entradas analógicas | 4 single-ended o 2 diferenciales, ADC 24 bits |

### Documentación

- [CR350 Series Product Manual](https://s.campbellsci.com/documents/au/manuals/cr350.pdf)
- [CR350-Series Specifications](https://s.campbellsci.com/documents/us/product-brochures/s_cr350-series.pdf)

## Medir lluvia: identificar el sensor es el paso que falta

### "Cantidad" y "tipo" vienen de sensores distintos

Esto condiciona todo lo demás:

| Qué querés | Sensor | Interfaz típica | Qué entrega |
|---|---|---|---|
| Solo cantidad | Pluviómetro de balancín (TE525, 52202, TB4) | pulsos (contacto seco) | acumulado, por conteo de vuelcos de 0,1 o 0,2 mm |
| Solo cantidad | RainVUE y similares | SDI-12 | acumulado e intensidad |
| **Cantidad + tipo** | Disdrómetro / sensor de tiempo presente (Campbell PWS100, Thies LPM, OTT Parsivel) | serie o SDI-12 | tipo según **WMO tabla 4680**, intensidad, acumulado, visibilidad, distribución de gotas |

**Un balancín no puede darte tipo de lluvia.** Solo cuenta vuelcos. Distinguir
llovizna / lluvia / nieve / granizo necesita un disdrómetro, que es un equipo de otro
orden de precio y entrega muchas más variables.

Si el "tipo de lluvia" es un requisito real, hay que confirmar que el sensor instalado
sea un disdrómetro. Si resulta ser un balancín, ese dato no existe y hay que decidir si
se compra otro sensor o se recorta el alcance.

### Cómo averiguar qué sensor es, sin desarmar nada

El CR350 ya lo sabe: **el programa CRBasic que tiene cargado nombra el sensor**.
Conectate por USB-C con *Device Configuration Utility* o LoggerNet y mirá el programa.
La instrucción de medición te dice la familia:

| Si ves en el programa | El sensor es |
|---|---|
| `PulseCount(... , 2, ...)` | balancín por contacto seco (switch closure) |
| `SDI12Recorder(...)` | sensor SDI-12, en C1 o C2 |
| `SerialOpen()` + `SerialIn()` | sensor serie, en COM2/COM3 |

Los nombres de las variables `Public` y las `DataTable` te dan el resto: si ves algo
como `Rain_mm` solo, es un balancín; si ves `PrecipType`, `SYNOP`, `Visibility` o
`ParticleCount`, es un disdrómetro.

Complementario: mirá a qué terminales del CR350 llega el cable del sensor. `P_SW` o
`P_LL` apunta a pulsos; `C1`/`C2` a SDI-12; `COM2`/`COM3` a serie.

### El diseño del payload para lluvia

La lluvia tiene dos propiedades que mandan sobre el diseño:

**1. No conviene muestrear.** No por falta de pasos satelitales — en Santiago hay ~26 por
día — sino por la **cuota de mensajes del plan de datos** y por la energía que cuesta cada
transmisión. Cada mensaje tiene que ser un **resumen del período**: cuánto llovió, con qué
intensidad máxima y media, de qué tipo, cuántos minutos.

**2. Los mensajes se pierden.** Por eso `acumulado_total` es un **contador acumulativo,
no un delta**. Si se pierde un mensaje, el siguiente sigue trayendo el total correcto y
el dato se auto-repara. Con deltas, un mensaje perdido es lluvia perdida para siempre.
`lluvia_periodo` va igual porque es barato y sirve de control cruzado.

El esquema está en `payload.py` como `ESQUEMA_LLUVIA`:

```
lluvia: 119 bits = 15 bytes de 20
  secuencia           8 bits
  tiempo             30 bits
  acumulado_total    18 bits  [0.0 .. 26214.3]  paso 0.1 mm
  lluvia_periodo     12 bits  [0.0 .. 409.5]    paso 0.1 mm
  intensidad_pico    10 bits  [0.1 .. 300.0]    log, paso 0.79% + cero exacto
  intensidad_media   10 bits  [0.1 .. 300.0]    log, paso 0.79% + cero exacto
  tipo_wmo            7 bits
  tipos_vistos        6 bits
  minutos_lluvia     10 bits
  bateria             8 bits  [2000.0 .. 3600.0]  paso 6.275 mV
  margen libre: 5 bytes
```

### Por qué la intensidad va en escala logarítmica

La intensidad de lluvia abarca tres órdenes de magnitud: una llovizna son 0,2 mm/h y un
chaparrón tropical 200. Con escala lineal y 10 bits, el paso sería 0,3 mm/h — y una
llovizna de 0,2 se perdería entera en un solo escalón.

En escala logarítmica el paso es un **porcentaje constante del valor**: 0,79% en todo el
rango. La llovizna se resuelve tan bien como el chaparrón, con los mismos 10 bits.

Además el crudo 0 está reservado para el **cero exacto**. "No llovió" es el caso más
frecuente en campo y tiene que viajar sin error de cuantización — si el cero se
cuantizara al mínimo del rango, cada período seco reportaría 0,1 mm de lluvia fantasma
y al cabo de un año tendrías decenas de mm inventados.

### Tipo de precipitación: WMO tabla 4680

Es el estándar que usan los disdrómetros para reportar tipo de precipitación: códigos
0 a 99, que entran en **7 bits**. Tanto el PWS100 como el Thies LPM lo emiten
directamente, así que no hay que inventar una codificación propia.

`tipos_vistos` es una máscara de 6 bits complementaria: qué tipos aparecieron en algún
momento del período (llovizna, lluvia, nieve, granizo, hielo, mixto), mientras que
`tipo_wmo` es el código dominante. Un frente que pasa de lluvia a granizo queda
registrado en la máscara aunque el código dominante sea uno solo.

> Advertencia del estado del arte: distintos disdrómetros discrepan bastante entre sí
> al clasificar tipo de precipitación, y la tabla 4680 no tiene categorías para
> algunas mezclas (graupel, lluvia con granizo blando). El tipo es un dato más
> incierto que la cantidad; tratalo como tal.

## Lo que falta definir

### 1. El modelo del sensor de lluvia (bloqueante para cerrar el esquema)

Mirá el programa CRBasic del CR350 como se describe arriba. Con eso sabemos si hay tipo
de precipitación disponible o solo cantidad, y qué registros Modbus exponer.

### 2. Rango y resolución reales

Los del esquema actual son razonables pero genéricos. Lo que conviene ajustar a tu sitio:

- **`acumulado_total`**: hoy llega a 26.214 mm con paso de 0,1 mm. Si se resetea por
  temporada, con menos bits alcanza y sobran para otra cosa.
- **`intensidad_pico`**: 300 mm/h es un techo tropical. Si tu sitio no pasa de 100,
  bajar el techo mejora la resolución.
- **El período entre mensajes**: define cuánto puede acumular `lluvia_periodo` y
  cuántos `minutos_lluvia` caben.

### 3. Dirección Modbus y baudrate

Y si el CR350 ya tiene un programa corriendo que haya que respetar en vez de reemplazar.
