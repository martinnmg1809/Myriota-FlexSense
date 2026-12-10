# Salida de campo — prueba del módem

Prueba del **firmware de fábrica**, sin compilar ni flashear nada. No necesita
credenciales de Device Manager.

---

## Qué se prueba y qué no

**El objetivo real de esta salida es el fix GNSS.** Adentro falló, y es la puerta de
todo lo demás: sin fix no hay timestamp válido ni transmisión.

| Se verifica hoy | Cómo |
|---|---|
| Arranca y corre la app de fábrica | banner en el log |
| **Consigue fix GNSS** | línea de posición, sin `GNSS Fix Failed` |
| Encola mensajes | líneas de cola/mensaje |

| **NO** se puede verificar hoy | Por qué |
|---|---|
| Que los mensajes llegaron | `message_store.py` y el Device Manager piden login |
| Cuándo pasa un satélite | Access Times está detrás del login |

> Si volvés con un fix GNSS exitoso, la salida fue un éxito. **No esperes
> confirmación de recepción**: esa parte está bloqueada hasta recuperar la contraseña.

---

## Antes de salir

- [ ] Cable **USB-C de datos** (el de solo carga no enumera el puerto)
- [ ] Notebook con batería suficiente para ~30 min
- [ ] Baterías AA de litio puestas, **o** el USB como única alimentación (sirve)
- [ ] Probar que el puerto aparece, **adentro**, antes de caminar:

```bash
ls /dev/ttyACM*
```

- [ ] Elegir el lugar: **cielo despejado**, lejos de paredes, techos y ventanas.
      Un balcón con pared de un lado sirve a medias; un patio abierto es mejor.

---

## El procedimiento

**1. Arrancá la captura antes de nada**, para no perderte el banner de arranque:

```bash
source Flex-SDK/.venv/bin/activate && python3 capturar.py
```

Se queda esperando el puerto si todavía no conectaste. Guarda todo en
`registros/campo-<fecha>.log`.

**2. Conectá el USB** al módulo.

**3. Apretá el botón físico una vez.** De fábrica el FlexSense está en *soft off*
consumiendo 1-2 µA. Si no lo apretás, no arranca.

**4. Dejalo quieto con vista al cielo y esperá.** El fix tarda **90 a 120 segundos**.
Dale al menos 5 minutos antes de darlo por fallido.

**5. Ctrl+C cuando termines.** Imprime un resumen automático.

---

## Qué vas a ver

El capturador marca las líneas importantes al vuelo:

```
·· identidad y versiones
>> intento de fix GNSS
** posición / mensajes
!! error o fix fallido
```

Si el puerto se cae (el módulo resetea o entra en sleep) **no se corta la sesión**:
reabre solo y sigue. Eso es exactamente lo que `updater.py -l` no hace, y por lo que
se murió la sesión anterior.

---

## Si algo sale mal, ahí mismo

| Síntoma | Qué hacer |
|---|---|
| No aparece el puerto | ¿cable de datos? ¿apretaste el botón? probá otro puerto USB |
| Arranca y no dice nada más | normal entre jobs; esperá |
| `GNSS Fix Failed` con cielo despejado | movete a cielo más abierto y repetí; dale 5 min |
| El log queda vacío | ¿arrancaste la captura antes de conectar? |

---

## Al volver

Si cerraste la terminal sin leer el resumen:

```bash
python3 capturar.py --resumen registros/campo-<fecha>.log
```

Pegame ese resumen y lo interpretamos.

---

## La alternativa sin notebook

Baterías puestas, USB desconectado, afuera, botón, y conectarte con la app
**FlexAssist** por Bluetooth en la ventana de **60 segundos** de advertising. Muestra
posición GNSS, RSSI y batería.

Más cómodo, pero **no te da log**: solo ves el estado final, no qué hizo el firmware
para llegar ahí. Si el fix falla, con la app no vas a saber por qué. Por eso conviene
la notebook en esta primera salida.
